import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from unittest import mock

from podcaster import backends, mix, preflight, script, server, voices
from podcaster.engine import DummyEngine
from podcaster.render import Unfinished, render

DEMO = Path(__file__).parent.parent / "examples" / "demo-en.json"


class ScriptTest(unittest.TestCase):
    def test_demo_is_valid(self):
        self.assertGreater(script.estimate_minutes(script.load(DEMO)), 0.5)

    def test_rejects_unknown_host_and_emotion(self):
        data = json.loads(DEMO.read_text(encoding="utf-8"))
        data["hosts"]["A"] = "nobody"
        with self.assertRaises(script.ScriptError):
            script.validate(data)
        data["hosts"]["A"] = "lena"
        data["turns"][0]["emotion"] = "angry"
        with self.assertRaises(script.ScriptError):
            script.validate(data)

    def test_segments_inherit_and_validate(self):
        turn = {"speaker": "A", "emotion": "suspense", "segments": [{"text": "a"}, {"text": "b", "emotion": "whisper"}]}
        self.assertEqual([p["emotion"] for p in script.segments(turn)], ["suspense", "whisper"])
        data = {"language": "en", "hosts": {"A": "lena"}, "turns": [turn]}
        script.validate(data)
        turn["text"] = "both"
        with self.assertRaises(script.ScriptError):
            script.validate(data)

    def test_long_text_is_split_without_loss(self):
        text = " ".join(["This is a sentence."] * 40)
        parts = script.chunks(text)
        self.assertGreater(len(parts), 1)
        self.assertEqual(" ".join(parts), text)


class VoiceTest(unittest.TestCase):
    def test_shipped_clips_are_clean_and_documented(self):
        clips = sorted(voices.SHIPPED.glob("*.wav"))
        self.assertTrue(clips)
        documented = {f"{host}-{language}" for host, info in script.HOSTS.items() for language in info.get("references", {})}
        self.assertEqual(documented, {clip.stem for clip in clips})
        self.assertEqual(documented, {f"{host}-{language}" for host in script.HOSTS for language in script.LANGUAGES})
        for clip in clips:
            host, language = clip.stem.split("-")
            self.assertIn(language, script.HOSTS[host]["references"])
            wave, rate = sf.read(clip, dtype="float32")
            self.assertLess(mix.noise_floor(wave, rate), voices.MAX_FLOOR, clip.name)

    def test_local_clip_wins_over_shipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(voices.reference(None, "jonas", "en", tmp).parent, voices.SHIPPED)
            local = Path(tmp) / "jonas-en.wav"
            local.write_bytes(b"x")
            self.assertEqual(voices.reference(None, "jonas", "en", tmp), local)


class ProfileTest(unittest.TestCase):
    def test_every_profile_is_consistent(self):
        for name, profile in script.PROFILES.items():
            self.assertLessEqual(set(profile["emotions"]), set(script.EMOTIONS), name)
            self.assertLessEqual(profile["gap"], script.MAX_GAP, name)

    def test_profile_drives_gap_style_and_hints(self):
        turn = {"speaker": "A", "text": "The council met on Monday and approved the new budget after a long and lively debate."}
        data = {"language": "en", "profile": "news", "hosts": {"A": "lena"}, "turns": [turn] * 4}
        script.validate(data)
        self.assertEqual(script.gap_of(data, turn), 0.35)
        self.assertIn("newsreader", script.style_of(turn, "news"))
        self.assertEqual(script.lint(data), [])
        data["profile"] = "podcast"
        self.assertTrue(any("spoken markers" in hint for hint in script.lint(data)))


class AudioTest(unittest.TestCase):
    def test_overlap_shortens_the_mix(self):
        clip = np.full(1000, 0.1, dtype=np.float32)
        self.assertEqual(len(mix.assemble([(clip, 0, "a"), (clip, -0.2, "b")], 1000)), 1800)
        self.assertEqual(len(mix.assemble([(clip, 0, "a"), (clip, 0.5, "b")], 1000)), 2500)

    def test_end_slope_tells_rising_from_falling(self):
        rate = 48000
        t = np.arange(rate) / rate
        for end, check in ((150, self.assertGreater), (90, self.assertLess)):
            pitch = np.where(t < 0.85, 120, end)
            wave = (0.2 * np.sin(2 * np.pi * np.cumsum(pitch) / rate)).astype(np.float32)
            check(mix.end_slope(wave, rate), 1 if end > 120 else -1)

    def test_dynamics_survive_leveling(self):
        loud, quiet = (np.full(1000, v, dtype=np.float32) for v in (0.2, 0.05))
        out = mix.assemble([(loud, 0, "a"), (quiet, 0, "a")], 1000)
        self.assertAlmostEqual(out[500] / out[1500], 4, places=3)

    def test_render_reuses_cache(self):
        class Counting(DummyEngine):
            calls = 0

            def speak(self, *args, **kwargs):
                self.calls += 1
                return super().speak(*args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            engine = Counting()
            for _ in range(2):
                seconds = render(script.load(DEMO), engine, tmp / "a.mp3", tmp / "voices", tmp / "cache", log=lambda _: None)
            self.assertEqual(engine.calls, 10 + 4)  # both hosts are shipped
            self.assertGreater(seconds, 10)
            self.assertTrue((tmp / "a.mp3").stat().st_size > 0)
            self.assertFalse((tmp / "voices").exists())


class BackendTest(unittest.TestCase):
    MAC = {"system": "Darwin", "machine": "arm64", "cpus": 10, "apple_gpu": True, "nvidia_gpu": False, "vulkan": False}

    def survey(self, measured=None):
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "r.json"
            if measured:
                results.write_text(json.dumps(measured))
            with mock.patch.object(backends, "hardware", lambda: self.MAC), \
                    mock.patch.object(backends, "RESULTS", results), \
                    mock.patch.object(backends, "cpp_binary", lambda device: Path("bin")), \
                    mock.patch.object(backends, "cpp_models", lambda: ("a", "b")), \
                    mock.patch("importlib.util.find_spec", lambda name: True):
                return backends.survey()

    def test_mac_prefers_metal_until_measured(self):
        report = self.survey()
        self.assertEqual(report["use"], "cpp-metal")
        self.assertNotIn("torch-cuda", [c["name"] for c in report["configs"]])
        self.assertEqual(self.survey({"cpp-metal": 3.0, "torch-mps": 2.0})["use"], "torch-mps")



class ServerTest(unittest.TestCase):
    def call(self, method, **params):
        return server.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})

    def test_protocol_and_tools(self):
        self.assertIn("tools", self.call("initialize", protocolVersion="2025-06-18")["result"]["capabilities"])
        self.assertIsNone(server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        for tool in self.call("tools/list")["result"]["tools"]:
            if not tool["inputSchema"]["required"] and tool["name"] != "doctor":
                self.assertFalse(self.call("tools/call", name=tool["name"])["result"]["isError"])
        demo = json.loads(DEMO.read_text(encoding="utf-8"))
        result = self.call("tools/call", name="check_script", arguments={"script": demo})["result"]
        self.assertIn("valid", result["content"][0]["text"])

    def test_rejects_paths_in_names(self):
        demo = json.loads(DEMO.read_text(encoding="utf-8"))
        result = self.call("tools/call", name="render", arguments={"name": "../x", "script": demo})["result"]
        self.assertTrue(result["isError"])



class RemoteTest(unittest.TestCase):
    def test_parts_fill_the_same_cache_as_one_run(self):
        demo = json.loads(DEMO.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for i in (1, 2, 3):
                render(demo, DummyEngine(), tmp / "x.mp3", tmp / "voices", tmp / "cache", log=lambda _: None, part=(i, 3))
            self.assertFalse((tmp / "x.mp3").exists())
            engine = DummyEngine()
            engine.speak = mock.Mock(side_effect=AssertionError("everything should be cached"))
            render(demo, engine, tmp / "x.mp3", tmp / "voices", tmp / "cache", log=lambda _: None)
            self.assertTrue((tmp / "x.mp3").exists())

    def test_plan(self):
        sys.path.insert(0, str(DEMO.parent.parent / "scripts"))
        from plan_episodes import plan

        with mock.patch("podcaster.script.load", return_value={"turns": [1, 2, 3]}):
            episodes, work = plan(["episodes/a.json"], 10)
            self.assertEqual([w["part"] for w in work], ["1/3", "2/3", "3/3"])
            self.assertEqual(episodes[0]["name"], "a")
            with self.assertRaises(ValueError):
                plan(["../a.json"], 1)


    def test_budget_resumes_from_the_cache(self):
        demo = json.loads(DEMO.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for runs in range(1, 100):
                try:
                    render(demo, DummyEngine(), tmp / "x.mp3", tmp / "v", tmp / "c", log=lambda _: None, budget=0)
                    break
                except Unfinished:
                    pass
            self.assertGreater(runs, 2)
            self.assertTrue((tmp / "x.mp3").exists())

    def test_preflight_picks_what_fits(self):
        facts = {"ram_gb": 8.3, "disk_gb": 20, "ffmpeg": True, "python": (3, 12), "missing_tools": [],
                 "blocked": {}, "packages": True}
        self.assertTrue(preflight.problems("torch", facts))
        self.assertEqual(preflight.problems("cpp", facts), [])
        facts["blocked"] = {"cpp": ["https://huggingface.co/x"]}
        self.assertIn("cannot reach", preflight.problems("cpp", facts)[0])


if __name__ == "__main__":
    unittest.main()
