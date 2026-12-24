FROM node:22-alpine

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /workspace

COPY package.json package-lock.json ./
COPY apps/web/package.json ./apps/web/package.json
COPY packages/shared/package.json ./packages/shared/package.json
RUN npm ci

COPY . .
RUN npm run build --workspace @itclub/web \
    && chown -R node:node /workspace

ENV NODE_ENV=production
EXPOSE 3000
USER node
CMD ["npm", "run", "start", "--workspace", "@itclub/web"]