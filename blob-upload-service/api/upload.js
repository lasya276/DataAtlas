import { createHmac, timingSafeEqual, randomUUID } from 'node:crypto';
import { issueSignedToken } from '@vercel/blob';
import { handleUploadPresigned } from '@vercel/blob/client';

const MAX_UPLOAD_SIZE_BYTES = 52_428_800;
const RESERVATION_LIFETIME_MS = 5 * 60 * 1000;
const RESERVATION_TYPE = 'modelmind.create-upload';
const CSV_CONTENT_TYPE = 'text/csv';

class RequestError extends Error {
  constructor(statusCode, message) {
    super(message);
    this.statusCode = statusCode;
  }
}

function getConfiguredOrigins() {
  const raw = process.env.FRONTEND_ORIGIN;
  if (!raw || typeof raw !== 'string') return [];
  return raw
    .split(',')
    .map((origin) => origin.trim())
    .filter(Boolean);
}

function setCorsHeaders(req, res) {
  res.setHeader('Vary', 'Origin');
  res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

  const origin = req.headers.origin;
  if (!origin) return true;

  const configuredOrigins = getConfiguredOrigins();
  let sameOrigin = false;
  try {
    sameOrigin = new URL(origin).host === req.headers.host;
  } catch {
    return false;
  }

  if (!configuredOrigins.includes(origin) && !sameOrigin) return false;
  res.setHeader('Access-Control-Allow-Origin', origin);
  return true;
}

function isOriginAllowedForRequest(req, body) {
  if (body?.type === 'blob.upload-completed') {
    // Vercel Blob webhooks do not send a browser Origin header; signature is verified by the SDK.
    return true;
  }
  const configuredOrigins = getConfiguredOrigins();
  if (configuredOrigins.length > 0 && !req.headers.origin) {
    return false;
  }
  return true;
}

async function readJsonBody(req) {
  if (req.body && typeof req.body === 'object' && !Buffer.isBuffer(req.body)) {
    return req.body;
  }

  if (typeof req.body === 'string' || Buffer.isBuffer(req.body)) {
    try {
      return JSON.parse(req.body.toString());
    } catch {
      throw new RequestError(400, 'Request body must be valid JSON.');
    }
  }

  let rawBody = '';
  for await (const chunk of req) {
    rawBody += chunk.toString();
    if (Buffer.byteLength(rawBody) > 16 * 1024) {
      throw new RequestError(413, 'Request body is too large.');
    }
  }
  try {
    return JSON.parse(rawBody);
  } catch {
    throw new RequestError(400, 'Request body must be valid JSON.');
  }
}

function getReservationSecret() {
  const secret = process.env.UPLOAD_AUTH_SECRET;
  if (!secret || Buffer.byteLength(secret) < 32) {
    throw new Error('UPLOAD_AUTH_SECRET must be configured with at least 32 bytes.');
  }
  return secret;
}

function createReservation(datasetId, size) {
  const expiry = Date.now() + RESERVATION_LIFETIME_MS;
  const claims = {
    datasetId,
    pathname: `datasets/${datasetId}.csv`,
    size,
    expiry,
  };
  const encoded = Buffer.from(JSON.stringify(claims)).toString('base64url');
  const signature = createHmac('sha256', getReservationSecret())
    .update(encoded)
    .digest('hex');
  return { authorization: `${encoded}.${signature}`, expiry, ...claims };
}

function verifyReservation(authorization, { allowExpired = false } = {}) {
  if (typeof authorization !== 'string' || authorization.length > 2048) {
    throw new RequestError(400, 'Invalid or expired upload reservation.');
  }
  const [encoded, suppliedSignature, ...extra] = authorization.split('.');
  if (!encoded || !suppliedSignature || extra.length) {
    throw new RequestError(400, 'Invalid or expired upload reservation.');
  }

  const expectedSignature = createHmac('sha256', getReservationSecret())
    .update(encoded)
    .digest();
  if (!/^[0-9a-f]{64}$/i.test(suppliedSignature)) {
    throw new RequestError(400, 'Invalid or expired upload reservation.');
  }
  const providedSignature = Buffer.from(suppliedSignature, 'hex');
  if (
    providedSignature.length !== expectedSignature.length ||
    !timingSafeEqual(providedSignature, expectedSignature)
  ) {
    throw new RequestError(400, 'Invalid or expired upload reservation.');
  }

  let claims;
  try {
    claims = JSON.parse(Buffer.from(encoded, 'base64url').toString('utf8'));
  } catch {
    throw new RequestError(400, 'Invalid or expired upload reservation.');
  }

  if (
    !claims ||
    typeof claims.datasetId !== 'string' ||
    !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(
      claims.datasetId
    ) ||
    claims.pathname !== `datasets/${claims.datasetId}.csv` ||
    !Number.isSafeInteger(claims.size) ||
    claims.size < 1 ||
    claims.size > MAX_UPLOAD_SIZE_BYTES ||
    !Number.isSafeInteger(claims.expiry) ||
    (!allowExpired && claims.expiry <= Date.now()) ||
    claims.expiry > Date.now() + RESERVATION_LIFETIME_MS
  ) {
    throw new RequestError(400, 'Invalid or expired upload reservation.');
  }
  return claims;
}

function validateCreateRequest(body) {
  if (
    !body ||
    body.type !== RESERVATION_TYPE ||
    !body.payload ||
    typeof body.payload !== 'object'
  ) {
    throw new RequestError(400, 'Invalid upload authorization request.');
  }

  const { filename, size } = body.payload;
  if (
    typeof filename !== 'string' ||
    !filename ||
    filename !== filename.trim() ||
    filename.length > 255 ||
    filename.length <= 4 ||
    filename === '.' ||
    filename === '..' ||
    filename.includes('..') ||
    /[\x00-\x1f\x7f/\\"']/.test(filename) ||
    !filename.toLowerCase().endsWith('.csv')
  ) {
    throw new RequestError(400, 'Only CSV filenames are supported.');
  }
  if (!Number.isSafeInteger(size) || size < 1 || size > MAX_UPLOAD_SIZE_BYTES) {
    throw new RequestError(413, 'File size exceeds the maximum allowed limit of 50 MiB.');
  }
}

function validatePresignedRequest(body) {
  if (body?.type === 'blob.upload-completed') {
    if (!body.payload || typeof body.payload !== 'object' || !body.payload.blob) {
      throw new RequestError(400, 'Invalid upload completion callback.');
    }
    return;
  }
  if (
    body?.type !== 'blob.generate-presigned-url' ||
    !body.payload ||
    typeof body.payload !== 'object'
  ) {
    throw new RequestError(400, 'Invalid presigned upload request.');
  }

  const { pathname, clientPayload, multipart } = body.payload;
  const reservation = verifyReservation(clientPayload);
  if (pathname !== reservation.pathname || multipart !== false) {
    throw new RequestError(400, 'Upload request does not match its reservation.');
  }
}

function createUploadReservation(body, res) {
  validateCreateRequest(body);
  const datasetId = randomUUID();
  const reservation = createReservation(datasetId, body.payload.size);
  res.status(200).json({
    dataset_id: datasetId,
    pathname: reservation.pathname,
    authorization: reservation.authorization,
    expires_at: reservation.expiry,
  });
}

export function createUploadHandler({
  issueSignedTokenFn = issueSignedToken,
  handleUploadPresignedFn = handleUploadPresigned,
} = {}) {
  return async function handler(req, res) {
    if (!setCorsHeaders(req, res)) {
      res.status(403).json({ error: 'Origin is not allowed.' });
      return;
    }
    if (req.method === 'OPTIONS') {
      res.status(204).end();
      return;
    }
    if (req.method !== 'POST') {
      res.status(405).json({ error: 'Method not allowed.' });
      return;
    }

    try {
      const body = await readJsonBody(req);
      if (!isOriginAllowedForRequest(req, body)) {
        res.status(403).json({ error: 'Origin is required for upload requests.' });
        return;
      }

      if (body?.type === RESERVATION_TYPE) {
        createUploadReservation(body, res);
        return;
      }

      validatePresignedRequest(body);
      const result = await handleUploadPresignedFn({
        body,
        request: req,
        getSignedToken: async (pathname, clientPayload, multipart) => {
          const reservation = verifyReservation(clientPayload);
          if (pathname !== reservation.pathname || multipart !== false) {
            throw new RequestError(400, 'Upload request does not match its reservation.');
          }

          const token = await issueSignedTokenFn({
            pathname: reservation.pathname,
            operations: ['put'],
            allowedContentTypes: [CSV_CONTENT_TYPE],
            maximumSizeInBytes: reservation.size,
            validUntil: reservation.expiry,
          });
          return {
            token,
            urlOptions: {
              allowedContentTypes: [CSV_CONTENT_TYPE],
              maximumSizeInBytes: reservation.size,
              validUntil: reservation.expiry,
              addRandomSuffix: false,
              allowOverwrite: false,
              tokenPayload: clientPayload,
            },
          };
        },
        onUploadCompleted: async ({ blob, tokenPayload }) => {
          const reservation = verifyReservation(tokenPayload, { allowExpired: true });
          const contentType =
            typeof blob.contentType === 'string'
              ? blob.contentType.split(';', 1)[0].trim().toLowerCase()
              : '';
          if (
            blob.pathname !== reservation.pathname ||
            contentType !== CSV_CONTENT_TYPE ||
            (Number.isSafeInteger(blob.size) && blob.size !== reservation.size)
          ) {
            throw new Error('Completed Blob does not match its upload reservation.');
          }
        },
      });
      res.status(200).json(result);
    } catch (error) {
      if (error instanceof RequestError) {
        res.status(error.statusCode).json({ error: error.message });
        return;
      }

      console.error('Blob upload service request failed:', error);
      res.status(500).json({ error: 'Blob upload authorization failed.' });
    }
  };
}

export default createUploadHandler();
