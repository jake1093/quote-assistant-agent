# Runs the Streamlit demo. Used by Hugging Face Spaces (Docker SDK), and works anywhere Docker runs.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Hugging Face Spaces runs containers as user 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/app/.venv/bin:$PATH \
    UV_COMPILE_BYTECODE=1
WORKDIR /home/user/app

COPY --chown=user pyproject.toml uv.lock README.md ./
COPY --chown=user src ./src
COPY --chown=user data ./data
COPY --chown=user app.py ./
RUN uv sync --frozen --no-dev

EXPOSE 7860
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0", "--server.headless=true"]
