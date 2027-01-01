# Remote mode

GitHub Actions records the episode, nothing has to be installed on your machine.

Work in your own copy, not in the template: on GitHub choose **Use this template**, then **Create a new repository**. It may be private. If the button is missing, fork instead and enable workflows in the Actions tab of the fork.

1. An agent or you write the script as `episodes/<name>.json` ([format](script-format.md)). Use letters, digits, `-` and `_` in the name.
2. Commit and push. Nothing starts by itself.
3. Start the workflow: Actions tab, `episode`, **Run workflow**, enter the path of the script. Or:

```bash
gh workflow run episode.yml -f script=episodes/<name>.json
```

4. Download the artifact `episode-<name>` from the finished run, or:

```bash
gh run download --name episode-<name>
```

The turns are recorded in parallel jobs, ten by default. Recording runs on CPU and takes several times the length of the audio, divided by the number of jobs, plus a few minutes of setup per job. The model is downloaded once and then comes from the Actions cache.

## Before you use it

- In a public repository, scripts are visible to everyone and artifacts to every signed-in user. Use your own private copy for private episodes, its free minutes are limited.
- GitHub's [terms for Actions](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features) restrict GitHub-hosted runners to work related to the software project of the repository. Producing episodes of your own may fall outside that, and GitHub can then limit the account.
- A job may run for at most 6 hours. For long episodes keep the number of jobs high.
