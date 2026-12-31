'use strict';

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const crypto = require('node:crypto');

const HEALTH_BODY = Buffer.from('yunbot-docs ok');
const MIN_COMPRESS_SIZE = 1024;
const MAX_COMPRESSION_CACHE = 200;
const IMMUTABLE_CACHE = 'public, max-age=31536000, immutable';
const DEFAULT_CACHE = 'public, max-age=3600';
const HASHED_ASSET_RE = /\.[0-9a-f]{8,}\.(?:min\.)?[a-z0-9]+$/i;
const BROTLI_OPTIONS = {
  params: {
    [zlib.constants.BROTLI_PARAM_QUALITY]: 4,
  },
};

const MIME_TYPES = new Map(Object.entries({
  '.html': 'text/html; charset=utf-8',
  '.htm': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.cjs': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.wasm': 'application/wasm',
}));

const COMPRESSIBLE_TYPES = new Set([
  'text/html',
  'text/css',
  'text/plain',
  'text/markdown',
  'text/xml',
  'application/javascript',
  'application/json',
  'application/xml',
  'application/manifest+json',
  'application/xhtml+xml',
  'image/svg+xml',
]);

function mimeFor(filePath) {
  return MIME_TYPES.get(path.extname(filePath).toLowerCase()) || 'application/octet-stream';
}

function isCompressibleType(contentType) {
  return COMPRESSIBLE_TYPES.has(contentType.split(';')[0].trim().toLowerCase());
}

function parseAcceptEncoding(header) {
  const accepted = new Map();
  if (!header) return accepted;
  for (const part of header.split(',')) {
    const [rawName, ...params] = part.trim().split(';');
    const name = rawName.trim().toLowerCase();
    if (!name) continue;
    let q = 1;
    for (const param of params) {
      const [key, value] = param.trim().split('=');
      if (key && key.trim().toLowerCase() === 'q' && value !== undefined) {
        const parsed = Number.parseFloat(value);
        if (!Number.isNaN(parsed)) q = parsed;
      }
    }
    accepted.set(name, q);
  }
  return accepted;
}

function chooseEncoding(header) {
  if (!header) return null;
  const accepted = parseAcceptEncoding(header);
  const quality = (name) => {
    if (accepted.has(name)) return accepted.get(name);
    if (accepted.has('*')) return accepted.get('*');
    return 0;
  };
  if (quality('br') > 0) return 'br';
  if (quality('gzip') > 0) return 'gzip';
  return null;
}

function ifNoneMatchMatches(header, etag) {
  if (!header) return false;
  const stripWeak = (value) => value.trim().replace(/^W\//, '');
  const target = stripWeak(etag);
  return header.split(',').some((part) => {
    const candidate = part.trim();
    return candidate === '*' || stripWeak(candidate) === target;
  });
}

function withinRoot(root, candidate) {
  return candidate === root || candidate.startsWith(root + path.sep);
}

function sendText(req, res, status, text, extraHeaders = {}) {
  const body = Buffer.from(text);
  const headers = {
    'Content-Type': 'text/plain; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Length': body.length,
    ...extraHeaders,
  };
  res.writeHead(status, headers);
  if (req.method === 'HEAD') res.end();
  else res.end(body);
}

function createStaticServer(options = {}) {
  const docRoot = options.docRoot || process.env.DOC_ROOT || path.join(__dirname, '..', 'current');
  const logger = options.logger || console;
  const compressionCache = new Map();

  function putCompressed(key, value) {
    if (compressionCache.size >= MAX_COMPRESSION_CACHE) {
      const oldest = compressionCache.keys().next().value;
      if (oldest !== undefined) compressionCache.delete(oldest);
    }
    compressionCache.set(key, value);
  }

  function compressFile(key, raw, encoding) {
    let pending = compressionCache.get(key);
    if (pending) return pending;
    pending = new Promise((resolve, reject) => {
      const done = (err, result) => {
        if (err) {
          compressionCache.delete(key);
          reject(err);
          return;
        }
        resolve(result);
      };
      if (encoding === 'br') {
        zlib.brotliCompress(raw, BROTLI_OPTIONS, done);
      } else {
        zlib.gzip(raw, done);
      }
    });
    putCompressed(key, pending);
    return pending;
  }

  function sendHealth(req, res) {
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
      'Content-Length': HEALTH_BODY.length,
    });
    if (req.method === 'HEAD') res.end();
    else res.end(HEALTH_BODY);
  }

  async function sendNotFound(req, res, realRoot) {
    if (realRoot) {
      try {
        const notFoundPath = await fs.promises.realpath(path.join(realRoot, '404.html'));
        if (withinRoot(realRoot, notFoundPath)) {
          const stat = await fs.promises.stat(notFoundPath);
          if (stat.isFile()) {
            await serveFile(req, res, notFoundPath, stat, 404, 'no-cache');
            return;
          }
        }
      } catch (err) {
        if (err.code !== 'ENOENT' && err.code !== 'ENOTDIR' && err.code !== 'ELOOP') throw err;
      }
    }
    sendText(req, res, 404, 'Not Found', { 'Cache-Control': 'no-cache' });
  }

  async function serveFile(req, res, filePath, stat, status = 200, cacheOverride = null) {
    const raw = await fs.promises.readFile(filePath);
    const contentType = mimeFor(filePath);
    const cacheControl = cacheOverride
      || (contentType.startsWith('text/html')
        ? 'no-cache'
        : (HASHED_ASSET_RE.test(path.basename(filePath)) ? IMMUTABLE_CACHE : DEFAULT_CACHE));
    const hash = crypto.createHash('sha256').update(raw).digest('hex');

    let encoding = null;
    if (isCompressibleType(contentType) && raw.length > MIN_COMPRESS_SIZE) {
      encoding = chooseEncoding(req.headers['accept-encoding']);
    }

    let body = raw;
    let etag = `"${hash}"`;
    if (encoding) {
      const cacheKey = `${filePath}:${stat.mtimeMs}:${stat.size}:${encoding}`;
      body = await compressFile(cacheKey, raw, encoding);
      etag = `"${hash}-${encoding}"`;
    }

    const headers = {
      'Content-Type': contentType,
      'Cache-Control': cacheControl,
      'ETag': etag,
      'Vary': 'Accept-Encoding',
      'X-Content-Type-Options': 'nosniff',
    };
    if (encoding) headers['Content-Encoding'] = encoding;

    if (status === 200 && ifNoneMatchMatches(req.headers['if-none-match'], etag)) {
      res.writeHead(304, headers);
      res.end();
      return;
    }

    headers['Content-Length'] = body.length;
    res.writeHead(status, headers);
    if (req.method === 'HEAD') res.end();
    else res.end(body);
  }

  async function handleRequest(req, res) {
    const method = req.method || 'GET';
    if (method !== 'GET' && method !== 'HEAD') {
      sendText(req, res, 405, 'Method Not Allowed', { Allow: 'GET, HEAD', 'Cache-Control': 'no-cache' });
      return;
    }

    const rawUrl = req.url || '/';
    const queryIndex = rawUrl.indexOf('?');
    const rawPath = queryIndex >= 0 ? rawUrl.slice(0, queryIndex) : rawUrl;
    const rawQuery = queryIndex >= 0 ? rawUrl.slice(queryIndex + 1) : '';
    if (!rawPath.startsWith('/')) {
      sendText(req, res, 400, 'Bad Request');
      return;
    }

    let decodedPath;
    try {
      decodedPath = decodeURIComponent(rawPath);
    } catch {
      sendText(req, res, 400, 'Bad Request');
      return;
    }
    if (decodedPath.includes('\0') || decodedPath.includes('\\')) {
      await sendNotFound(req, res, null);
      return;
    }
    const segments = decodedPath.split('/');
    if (segments.some((segment) => segment === '..' || segment === '.')) {
      await sendNotFound(req, res, null);
      return;
    }

    if (decodedPath === '/healthz') {
      sendHealth(req, res);
      return;
    }

    let realRoot;
    try {
      realRoot = await fs.promises.realpath(docRoot);
    } catch (err) {
      if (err.code === 'ENOENT' || err.code === 'ENOTDIR' || err.code === 'ELOOP') {
        await sendNotFound(req, res, null);
        return;
      }
      throw err;
    }

    const rootStat = await fs.promises.stat(realRoot);
    if (!rootStat.isDirectory()) {
      await sendNotFound(req, res, null);
      return;
    }

    const candidate = path.resolve(realRoot, '.' + decodedPath);
    if (!withinRoot(realRoot, candidate)) {
      await sendNotFound(req, res, realRoot);
      return;
    }

    let realTarget;
    try {
      realTarget = await fs.promises.realpath(candidate);
    } catch (err) {
      if (err.code === 'ENOENT' || err.code === 'ENOTDIR' || err.code === 'ELOOP') {
        await sendNotFound(req, res, realRoot);
        return;
      }
      throw err;
    }
    if (!withinRoot(realRoot, realTarget)) {
      await sendNotFound(req, res, realRoot);
      return;
    }

    let stat = await fs.promises.stat(realTarget);
    if (stat.isDirectory()) {
      if (!decodedPath.endsWith('/')) {
        const lastSegment = rawPath.split('/').filter(Boolean).pop() || '';
        const location = `${lastSegment}/${rawQuery ? `?${rawQuery}` : ''}`;
        res.writeHead(301, { Location: location, 'Content-Length': 0 });
        res.end();
        return;
      }
      let indexPath;
      try {
        indexPath = await fs.promises.realpath(path.join(realTarget, 'index.html'));
      } catch (err) {
        if (err.code === 'ENOENT' || err.code === 'ENOTDIR' || err.code === 'ELOOP') {
          await sendNotFound(req, res, realRoot);
          return;
        }
        throw err;
      }
      if (!withinRoot(realRoot, indexPath)) {
        await sendNotFound(req, res, realRoot);
        return;
      }
      stat = await fs.promises.stat(indexPath);
      if (!stat.isFile()) {
        await sendNotFound(req, res, realRoot);
        return;
      }
      await serveFile(req, res, indexPath, stat);
      return;
    }

    if (!stat.isFile()) {
      await sendNotFound(req, res, realRoot);
      return;
    }
    await serveFile(req, res, realTarget, stat);
  }

  const server = http.createServer((req, res) => {
    handleRequest(req, res).catch((err) => {
      if (typeof logger.error === 'function') logger.error('request failed:', err);
      if (!res.headersSent) {
        sendText(req, res, 500, 'Internal Server Error');
      } else if (!res.writableEnded) {
        res.end();
      }
    });
  });

  server.on('clientError', (err, socket) => {
    if (typeof logger.error === 'function') logger.error('client error:', err);
    socket.destroy();
  });

  return server;
}

function start() {
  const host = process.env.HOST || '127.0.0.1';
  const port = Number.parseInt(process.env.PORT || '4180', 10);
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    console.error(`Invalid PORT: ${process.env.PORT}`);
    process.exit(1);
  }
  const server = createStaticServer();
  server.listen(port, host, () => {
    const address = server.address();
    const actualPort = address && typeof address === 'object' ? address.port : port;
    console.log(`yunbot-docs listening on http://${host}:${actualPort}`);
  });

  let shuttingDown = false;
  const shutdown = () => {
    if (shuttingDown) return;
    shuttingDown = true;
    server.close(() => process.exit(0));
    if (typeof server.closeIdleConnections === 'function') server.closeIdleConnections();
    setTimeout(() => process.exit(0), 5000).unref();
  };
  process.on('SIGTERM', shutdown);
  process.on('SIGINT', shutdown);
}

module.exports = { createStaticServer };

if (require.main === module) start();
