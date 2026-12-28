FROM node:22-bookworm-slim
WORKDIR /web
COPY package*.json .
RUN npm ci
COPY . .
ARG API_INTERNAL=http://api:8000
ENV NEXT_TELEMETRY_DISABLED=1 API_INTERNAL=$API_INTERNAL
RUN sh setup-pdf.sh && npm run build
USER node
CMD ["npm","start"]
