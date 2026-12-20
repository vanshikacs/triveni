FROM node:22.20-bookworm-slim AS web
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY index.html vite.config.ts tsconfig*.json ./
COPY src src
COPY public public
COPY data data
COPY docs/product-engine-evaluation.json docs/product-engine-evaluation.json
COPY scripts/worker-template.js scripts/worker-template.js
ARG VITE_OSM_TILE_URL
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY server/requirements.txt server/constraints-tested.txt ./server/
RUN pip install --no-cache-dir -r server/requirements.txt -c server/constraints-tested.txt
COPY server server
COPY scripts/jury_showcase.py scripts/jury_voice.py scripts/community_demo.py scripts/prepare_up_rise.py ./scripts/
COPY data data
COPY --from=web /app/dist dist
ENV TRIVENI_SERVE_WEB=1 PYTHONUNBUFFERED=1
CMD ["python","-m","server.serve"]
