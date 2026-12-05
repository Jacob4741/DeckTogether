FROM node:24-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --include=dev --no-audit --no-fund
COPY tsconfig.json ./
COPY src ./src
RUN npm run build && chown -R node:node /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=4111 MASTRA_TELEMETRY_DISABLED=1
EXPOSE 4111
USER node
CMD ["npm", "run", "start"]
