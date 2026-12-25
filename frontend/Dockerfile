FROM node:22-bookworm-slim
WORKDIR /web
COPY package*.json .
RUN npm ci
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN sh setup-pdf.sh && npm run build
USER node
CMD ["npm","start"]
