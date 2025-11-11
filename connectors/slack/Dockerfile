FROM node:18-alpine

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm install

# Copy application files (if any exist)
COPY . .

# Create a minimal index.js if it doesn't exist
RUN if [ ! -f index.js ]; then \
    echo 'console.log("Slack Connector started. Waiting for implementation...");' > index.js && \
    echo 'setInterval(() => {}, 1000);' >> index.js; \
    fi

CMD ["node", "index.js"]
