Playwright Docker helper

Build and run a container that installs Playwright and its browsers (useful when local Python/pip is broken):

Build the image:

```bash
docker build -f Dockerfile.playwright -t job-agent-playwright .
```

Run the container (will run `app/main.py`):

```bash
docker run --rm job-agent-playwright
```

If you want an interactive shell in the container to run tests:

```bash
docker run --rm -it job-agent-playwright /bin/bash
```

Note: Docker must be installed and running on your machine.
