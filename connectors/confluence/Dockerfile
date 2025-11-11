FROM node:18-alpine

WORKDIR /app

# Create a minimal package.json
RUN echo '{"name":"confluence-connector","version":"1.0.0","main":"index.js"}' > package.json

# Create a minimal index.js that just runs and waits
RUN echo 'console.log("Confluence Connector started. Waiting for implementation...");' > index.js && \
    echo 'setInterval(() => {}, 1000);' >> index.js

CMD ["node", "index.js"]
