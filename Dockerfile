FROM python:3.12-slim

COPY . /app
WORKDIR /app

RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Agregar uv al PATH
ENV PATH="/root/.local/bin:${PATH}"

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-cache --no-dev

COPY main.py .

EXPOSE 3000

CMD ["uv", "run", "python", "main.py"]

# docker build -t mpc_rdp .
# docker run -p 3000:3000 --env-file .env --name mcp_rdp1 mpc_rdp