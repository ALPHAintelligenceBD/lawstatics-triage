FROM node:20-alpine
WORKDIR /app
COPY apps/dashboard/package.json apps/dashboard/package-lock.json* ./
RUN npm install
COPY apps/dashboard ./
CMD ["npm", "run", "dev"]
