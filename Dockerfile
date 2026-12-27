FROM python:3.12-slim

RUN useradd -m --shell /bin/false user

RUN pip install --no-cache uv

RUN mkdir -p /home/user/app && chown -R user:user /home/user/app

WORKDIR /home/user/app

USER user

COPY --chown=user:user uv.lock pyproject.toml ./

RUN uv sync --frozen --no-dev --no-install-project

COPY --chown=user:user api ./api

CMD ["uv", "run", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
