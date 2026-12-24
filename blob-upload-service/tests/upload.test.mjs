import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { Readable } from 'node:stream';
import test from 'node:test';
import { createUploadHandler } from '../api/upload.js';

const SECRET = 'test-secret-with-more-than-thirty-two-bytes-length!';
const MAX_UPLOAD_SIZE_BYTES = 52_428_800;

function createMockRes() {
  return {
    statusCode: 200,
    headers: {},
    body: undefined,
    ended: false,
    setHeader(name, value) {
      this.headers[name.toLowerCase()] = value;
    },
    status(code) {
      this.statusCode = code;
      return this;
    },
    json(payload) {
      this.body = payload;
      this.ended = true;
      return this;
    },
    end() {
      this.ended = true;
      return this;
    },
  };
}

function createMockReq({ method = 'POST', headers = {}, body } = {}) {
  const req = Readable.from(body === undefined ? [] : [JSON.stringify(body)]);
  req.method = method;
  req.headers = {
    host: 'upload.example.com',
    'content-type': 'application/json',
    ...headers,
  };
  return req;
}

function signClaims(claims, secret = SECRET) {
  const encoded = Buffer.from(JSON.stringify(claims)).toString('base64url');
  const signature = createHmac('sha256', secret).update(encoded).digest('hex');
  return `${encoded}.${signature}`;
}

test.beforeEach(() => {
  process.env.UPLOAD_AUTH_SECRET = SECRET;
  process.env.FRONTEND_ORIGIN = 'https://modelmind.example.com, https://preview.example.com';
});

test('creates valid reservation for allowed origin and enforces exact reserved size', async () => {
  const tokenCalls = [];
  const urlOptionCalls = [];

  const handler = createUploadHandler({
    issueSignedTokenFn: async (options) => {
      tokenCalls.push(options);
      return { delegationToken: 'tok', clientSigningToken: 'sig' };
    },
    handleUploadPresignedFn: async ({ body, getSignedToken }) => {
      const result = await getSignedToken(
        body.payload.pathname,
        body.payload.clientPayload,
        body.payload.multipart
      );
      urlOptionCalls.push(result.urlOptions);
      return { type: body.type, presignedUrlPayload: { presignedUrl: 'https://blob.example/put' } };
    },
  });

  // 1. Reserve 1234 bytes
  const createRes = createMockRes();
  await handler(
    createMockReq({
      headers: { origin: 'https://modelmind.example.com' },
      body: { type: 'modelmind.create-upload', payload: { filename: 'customers.csv', size: 1234 } },
    }),
    createRes
  );

  assert.equal(createRes.statusCode, 200);
  assert.equal(createRes.headers['access-control-allow-origin'], 'https://modelmind.example.com');
  assert.match(createRes.body.dataset_id, /^[0-9a-f-]{36}$/);
  assert.equal(createRes.body.pathname, `datasets/${createRes.body.dataset_id}.csv`);

  // 2. Request presigned URL using the reservation
  const presignRes = createMockRes();
  await handler(
    createMockReq({
      headers: { origin: 'https://preview.example.com' },
      body: {
        type: 'blob.generate-presigned-url',
        payload: {
          pathname: createRes.body.pathname,
          clientPayload: createRes.body.authorization,
          multipart: false,
        },
      },
    }),
    presignRes
  );

  assert.equal(presignRes.statusCode, 200);
  assert.equal(tokenCalls.length, 1);
  assert.equal(tokenCalls[0].maximumSizeInBytes, 1234);
  assert.equal(tokenCalls[0].allowedContentTypes[0], 'text/csv');
  assert.equal(urlOptionCalls[0].maximumSizeInBytes, 1234);
  assert.equal(urlOptionCalls[0].allowOverwrite, false);
  assert.equal(urlOptionCalls[0].addRandomSuffix, false);
});

test('rejects unsafe filenames and invalid upload sizes', async () => {
  const handler = createUploadHandler();
  const badFilenames = [
    '../evil.csv',
    'dir/file.csv',
    'dir\\file.csv',
    'a..b.csv',
    'evil"name.csv',
    "evil'name.csv",
    'evil\rname.csv',
    'evil\nname.csv',
    'evil\x00name.csv',
    ' leading.csv',
    'trailing.csv ',
    '.csv',
    'data.xlsx',
    `${'a'.repeat(252)}.csv`,
  ];

  for (const filename of badFilenames) {
    const res = createMockRes();
    await handler(
      createMockReq({
        headers: { origin: 'https://modelmind.example.com' },
        body: { type: 'modelmind.create-upload', payload: { filename, size: 10 } },
      }),
      res
    );
    assert.equal(res.statusCode, 400, `Expected 400 for filename: ${JSON.stringify(filename)}`);
  }

  for (const size of [0, -1, 10.5, MAX_UPLOAD_SIZE_BYTES + 1]) {
    const res = createMockRes();
    await handler(
      createMockReq({
        headers: { origin: 'https://modelmind.example.com' },
        body: { type: 'modelmind.create-upload', payload: { filename: 'ok.csv', size } },
      }),
      res
    );
    assert.equal(res.statusCode, 413, `Expected 413 for size: ${size}`);
  }
});

test('rejects tampered and expired HMAC reservations', async () => {
  const handler = createUploadHandler({
    issueSignedTokenFn: async () => {
      throw new Error('Should not issue token for invalid reservation');
    },
    handleUploadPresignedFn: async () => {
      throw new Error('Should not call handleUploadPresigned for invalid reservation');
    },
  });

  const datasetId = 'f873b3e4-8e88-4df3-93be-533e01ac1323';
  const expiredAuth = signClaims({
    datasetId,
    pathname: `datasets/${datasetId}.csv`,
    size: 50,
    expiry: Date.now() - 1000,
  });
  const tamperedAuth = signClaims(
    {
      datasetId,
      pathname: `datasets/${datasetId}.csv`,
      size: 50,
      expiry: Date.now() + 60_000,
    },
    'wrong-secret-value-wrong-secret-value-wrong-secret!'
  );

  for (const auth of [expiredAuth, tamperedAuth, 'not-a-valid-token']) {
    const res = createMockRes();
    await handler(
      createMockReq({
        headers: { origin: 'https://modelmind.example.com' },
        body: {
          type: 'blob.generate-presigned-url',
          payload: {
            pathname: `datasets/${datasetId}.csv`,
            clientPayload: auth,
            multipart: false,
          },
        },
      }),
      res
    );
    assert.equal(res.statusCode, 400);
  }
});

test('validates browser origins and allows Vercel Blob webhooks without Origin', async () => {
  let completedCalled = false;
  const handler = createUploadHandler({
    handleUploadPresignedFn: async ({ body, onUploadCompleted }) => {
      const datasetId = 'f873b3e4-8e88-4df3-93be-533e01ac1323';
      const tokenPayload = signClaims({
        datasetId,
        pathname: `datasets/${datasetId}.csv`,
        size: 100,
        expiry: Date.now() - 5000, // expired after upload began
      });
      await onUploadCompleted({
        blob: { pathname: `datasets/${datasetId}.csv`, contentType: 'text/csv; charset=utf-8', size: 100 },
        tokenPayload,
      });
      completedCalled = true;
      return { type: body.type, response: 'ok' };
    },
  });

  // Disallowed origin rejected on OPTIONS and POST
  const badOptions = createMockRes();
  await handler(
    createMockReq({ method: 'OPTIONS', headers: { origin: 'https://evil.example.com' } }),
    badOptions
  );
  assert.equal(badOptions.statusCode, 403);

  const badPost = createMockRes();
  await handler(
    createMockReq({
      headers: { origin: 'https://evil.example.com' },
      body: { type: 'modelmind.create-upload', payload: { filename: 'ok.csv', size: 10 } },
    }),
    badPost
  );
  assert.equal(badPost.statusCode, 403);

  // Missing origin rejected on browser reservation request when FRONTEND_ORIGIN is set
  const noOriginCreate = createMockRes();
  await handler(
    createMockReq({
      headers: {},
      body: { type: 'modelmind.create-upload', payload: { filename: 'ok.csv', size: 10 } },
    }),
    noOriginCreate
  );
  assert.equal(noOriginCreate.statusCode, 403);

  // Missing origin ALLOWED on blob.upload-completed webhook
  const webhookRes = createMockRes();
  await handler(
    createMockReq({
      headers: {},
      body: {
        type: 'blob.upload-completed',
        payload: { blob: { pathname: 'datasets/f873b3e4-8e88-4df3-93be-533e01ac1323.csv' } },
      },
    }),
    webhookRes
  );
  assert.equal(webhookRes.statusCode, 200);
  assert.equal(completedCalled, true);
});

test('onUploadCompleted rejects mismatched completed Blob size, type, or pathname', async () => {
  const datasetId = 'f873b3e4-8e88-4df3-93be-533e01ac1323';
  const tokenPayload = signClaims({
    datasetId,
    pathname: `datasets/${datasetId}.csv`,
    size: 100,
    expiry: Date.now() + 60_000,
  });

  const mismatches = [
    { pathname: 'datasets/other.csv', contentType: 'text/csv', size: 100 },
    { pathname: `datasets/${datasetId}.csv`, contentType: 'application/json', size: 100 },
    { pathname: `datasets/${datasetId}.csv`, contentType: 'text/csv', size: 200 },
  ];

  for (const blob of mismatches) {
    const handler = createUploadHandler({
      handleUploadPresignedFn: async ({ onUploadCompleted }) => {
        await onUploadCompleted({ blob, tokenPayload });
        return { response: 'ok' };
      },
    });
    const res = createMockRes();
    await handler(
      createMockReq({
        headers: {},
        body: { type: 'blob.upload-completed', payload: { blob } },
      }),
      res
    );
    assert.equal(res.statusCode, 500);
  }
});
