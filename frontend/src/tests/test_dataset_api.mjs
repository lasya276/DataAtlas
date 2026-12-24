import assert from 'node:assert/strict';
import { createServer as createHttpServer } from 'node:http';
import path from 'node:path';
import { createServer } from 'vite';

const frontendRoot = path.resolve('.');
const datasetId = 'f873b3e4-8e88-4df3-93be-533e01ac1323';
const reservation = {
  dataset_id: datasetId,
  pathname: `datasets/${datasetId}.csv`,
  authorization: 'server-signed-reservation',
};
const serverState = { apiCalls: [], blobCalls: [], failFinalization: false };

async function loadDatasetApi(isProduction, uploadServiceUrl) {
  const datasetApiPath = '/src/api/datasetApi.js';
  const testOrigin = new URL(uploadServiceUrl).origin;
  const server = await createServer({
    configFile: false,
    root: frontendRoot,
    mode: isProduction ? 'production' : 'development',
    define: {
      'import.meta.env.PROD': JSON.stringify(isProduction),
      'import.meta.env.VITE_BLOB_UPLOAD_SERVICE_URL': JSON.stringify(
        uploadServiceUrl
      ),
    },
    optimizeDeps: { noDiscovery: true },
    plugins: [
      {
        name: 'modelmind-upload-test-mocks',
        enforce: 'pre',
        resolveId(source, importer) {
          if (source === 'virtual:modelmind-blob-client') {
            return '\0modelmind-blob-client';
          }
          if (
            source === 'virtual:modelmind-api-client' &&
            importer?.replace(/\\/g, '/').includes(datasetApiPath)
          ) {
            return '\0modelmind-api-client';
          }
          return null;
        },
        transform(source, id) {
          if (!id.replace(/\\/g, '/').includes(datasetApiPath)) return null;
          return source
            .replace(
              "from '@vercel/blob/client'",
              "from 'virtual:modelmind-blob-client'"
            )
            .replace("from './client'", "from 'virtual:modelmind-api-client'");
        },
        load(id) {
          if (id === '\0modelmind-blob-client') {
            return `
              const testUrl = ${JSON.stringify(testOrigin)};
              export async function uploadPresigned(pathname, file, options) {
                await fetch(testUrl + '/__test/blob', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    pathname,
                    filename: file.name,
                    access: options.access,
                    clientPayload: options.clientPayload,
                    hasAbortSignal: Boolean(options.abortSignal),
                  }),
                });
                options.onUploadProgress({ percentage: 51.6 });
                return { pathname };
              }
            `;
          }
          if (id === '\0modelmind-api-client') {
            return `
              const testUrl = ${JSON.stringify(testOrigin)};
              export default {
                async post(...args) {
                  if (args[0] === '/upload' && args[2]?.onUploadProgress) {
                    args[2].onUploadProgress({ loaded: 5, total: 10 });
                  }
                  const response = await fetch(testUrl + '/__test/api', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                      url: args[0],
                      body: args[1] instanceof FormData ? 'multipart' : args[1],
                      hasAbortSignal: Boolean(args[2]?.signal),
                    }),
                  });
                  const result = await response.json();
                  if (!response.ok) throw new Error(result.error);
                  return { data: result };
                }
              };
            `;
          }
          return null;
        },
      },
    ],
    server: { middlewareMode: true },
  });

  try {
    const module = await server.ssrLoadModule('/src/api/datasetApi.js');
    return { module, server };
  } catch (error) {
    await server.close();
    throw error;
  }
}

function createFile(name = 'customers.csv') {
  return Object.assign(new Blob(['name,age\nAda,36\n'], { type: 'text/csv' }), {
    name,
  });
}

const testServer = createHttpServer(async (req, res) => {
  let requestBody = '';
  for await (const chunk of req) requestBody += chunk.toString();
  const body = requestBody ? JSON.parse(requestBody) : {};
  res.setHeader('Content-Type', 'application/json');

  if (req.url === '/api/upload' && req.method === 'POST') {
    res.end(JSON.stringify(reservation));
  } else if (req.url === '/__test/blob') {
    serverState.blobCalls.push(body);
    res.end(JSON.stringify({ pathname: body.pathname }));
  } else if (req.url === '/__test/api') {
    serverState.apiCalls.push(body);
    if (serverState.failFinalization && body.url === '/upload/finalize') {
      res.statusCode = 500;
      res.end(JSON.stringify({ error: 'finalization failed' }));
    } else {
      res.end(
        JSON.stringify({ status: 'success', data: { dataset_id: 'server-id' } })
      );
    }
  } else {
    res.statusCode = 404;
    res.end(JSON.stringify({ error: 'Not found' }));
  }
});

await new Promise((resolve) => testServer.listen(0, '127.0.0.1', resolve));
const uploadServiceUrl = `http://127.0.0.1:${testServer.address().port}/api/upload`;
try {
  const production = await loadDatasetApi(true, uploadServiceUrl);
  try {
    const progress = [];
    const controller = new AbortController();
    const response = await production.module.uploadDataset(
      createFile(),
      (value) => progress.push(value),
      controller.signal
    );

    assert.equal(response.status, 'success');
    assert.deepEqual(progress, [52, 100]);
    assert.equal(serverState.blobCalls.length, 1);
    assert.equal(serverState.blobCalls[0].access, 'private');
    assert.equal(
      serverState.blobCalls[0].clientPayload,
      reservation.authorization
    );
    assert.equal(
      serverState.blobCalls[0].hasAbortSignal,
      true
    );
    assert.deepEqual(serverState.apiCalls[0], {
      url: '/upload/finalize',
      body: {
        dataset_id: reservation.dataset_id,
        pathname: reservation.pathname,
        filename: 'customers.csv',
      },
      hasAbortSignal: true,
    });

    serverState.failFinalization = true;
    await assert.rejects(
      production.module.uploadDataset(createFile(), () => {}, controller.signal),
      /finalization failed/
    );
    serverState.failFinalization = false;
  } finally {
    await production.server.close();
  }

  const development = await loadDatasetApi(false, uploadServiceUrl);
  try {
    const progress = [];
    const response = await development.module.uploadDataset(
      createFile(),
      (value) => progress.push(value)
    );
    assert.equal(response.status, 'success');
    assert.deepEqual(progress, [50]);
    assert.equal(serverState.apiCalls.at(-1).url, '/upload');
    assert.equal(serverState.apiCalls.at(-1).body, 'multipart');
    assert.equal(serverState.blobCalls.length, 2);
  } finally {
    await development.server.close();
  }
} finally {
  await new Promise((resolve) => testServer.close(resolve));
}

console.log('✓ Direct Blob upload, finalization failure, and local multipart flow passed.');
