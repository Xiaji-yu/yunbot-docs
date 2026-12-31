'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const zlib = require('node:zlib');
const crypto = require('node:crypto');
const net = require('node:net');
const { spawn } = require('node:child_process');

const { createStaticServer } = require('../index.cjs');

const SERVER_ENTRY = path.join(__dirname, '..', 'index.cjs');

function makeFixture() {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'yunbot-docs-server-'));
  const root = path.join(tmp, 'site');
  fs.mkdirSync(path.join(root, 'doc'), { recursive: true });
  fs.mkdirSync(path.join(root, 'assets'), { recursive: true });

  const filler = '\u4e2d\u6587\u6d4b\u8bd5 '.repeat(400);
  fs.writeFileSync(
    path.join(root, 'index.html'),
    `<!doctype html><html><body>INDEX_A ${filler}</body></html>`,
  );
  fs.writeFileSync(
    path.join(root, 'doc', 'index.html'),
    `<!doctype html><html><body>DOC_INDEX ${filler}</body></html>`,
  );
  fs.writeFileSync(
    path.join(root, '404.html'),
    `<!doctype html><html><body>NOT_FOUND_PAGE ${filler}</body></html>`,
  );
  fs.writeFileSync(path.join(root, 'assets', 'app.3f2a1b2c.min.js'), `console.log("${filler}");`);
  fs.writeFileSync(path.join(root, 'assets', 'plain.css'), `body { color: red; } /* ${filler} */`);
  fs.writeFileSync(path.join(tmp, 'secret.txt'), 'TOP_SECRET');
  return { tmp, root };
}

function startServer(docRoot) {
  const server = createStaticServer({
    docRoot,
    logger: { error() {} },
  });
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({
        server,
        port,
        close: () => new Promise((done) => server.close(done)),
      });
    });
  });
}

function request(port, pathname, options = {}) {
  const { method = 'GET', headers = {} } = options;
  return new Promise((resolve, reject) => {
    const req = http.request(
      { host: '127.0.0.1', port, path: pathname, method, headers },
      (res) => {
        const chunks = [];
        res.on('data', (chunk) => chunks.push(chunk));
        res.on('end', () => {
          resolve({
            status: res.statusCode,
            headers: res.headers,
            body: Buffer.concat(chunks),
          });
        });
      },
    );
    req.on('error', reject);
    req.end();
  });
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const probe = net.createServer();
    probe.once('error', reject);
    probe.listen(0, '127.0.0.1', () => {
      const { port } = probe.address();
      probe.close(() => resolve(port));
    });
  });
}

test('test_healthz_exact_body_and_head', async () => {
  const { tmp, root } = makeFixture();
  const app = await startServer(root);
  try {
    const res = await request(app.port, '/healthz');
    assert.equal(res.status, 200);
    assert.match(res.headers['content-type'], /^text\/plain/);
    assert.equal(res.body.toString(), 'yunbot-docs ok');

    const head = await request(app.port, '/healthz', { method: 'HEAD' });
    assert.equal(head.status, 200);
    assert.equal(head.body.length, 0);

    const compressed = await request(app.port, '/healthz', {
      headers: { 'Accept-Encoding': 'br' },
    });
    assert.equal(compressed.headers['content-encoding'], undefined);
    assert.equal(compressed.body.toString(), 'yunbot-docs ok');
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_methods_only_get_head', async () => {
  const { tmp, root } = makeFixture();
  const app = await startServer(root);
  try {
    for (const method of ['POST', 'PUT', 'DELETE']) {
      const res = await request(app.port, '/', { method });
      assert.equal(res.status, 405);
      assert.equal(res.headers.allow, 'GET, HEAD');
    }
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_serves_index_and_redirects_directory', async () => {
  const { tmp, root } = makeFixture();
  const app = await startServer(root);
  try {
    const rootIndex = await request(app.port, '/');
    assert.equal(rootIndex.status, 200);
    assert.match(rootIndex.body.toString(), /INDEX_A/);

    const docIndex = await request(app.port, '/doc/');
    assert.equal(docIndex.status, 200);
    assert.match(docIndex.body.toString(), /DOC_INDEX/);

    const redirect = await request(app.port, '/doc');
    assert.equal(redirect.status, 301);
    assert.equal(redirect.headers.location, 'doc/');
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_404_no_spa_fallback', async () => {
  const { tmp, root } = makeFixture();
  const app = await startServer(root);
  try {
    const res = await request(app.port, '/missing/deep/path');
    assert.equal(res.status, 404);
    assert.match(res.body.toString(), /NOT_FOUND_PAGE/);
    assert.doesNotMatch(res.body.toString(), /INDEX_A/);
    assert.equal(res.headers['cache-control'], 'no-cache');
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }

  const plain = makeFixture();
  fs.rmSync(path.join(plain.root, '404.html'));
  const app2 = await startServer(plain.root);
  try {
    const res = await request(app2.port, '/missing');
    assert.equal(res.status, 404);
    assert.equal(res.body.toString(), 'Not Found');
    assert.match(res.headers['content-type'], /^text\/plain/);
  } finally {
    await app2.close();
    fs.rmSync(plain.tmp, { recursive: true, force: true });
  }
});

test('test_rejects_traversal_nul_and_outside_symlink', async () => {
  const { tmp, root } = makeFixture();
  fs.symlinkSync(path.join(tmp, 'secret.txt'), path.join(root, 'link.txt'));
  const app = await startServer(root);
  try {
    const paths = [
      '/%2e%2e/secret.txt',
      '/%2e%2e%2fsecret.txt',
      '/..%2fsecret.txt',
      '/a%00b',
      '/link.txt',
    ];
    for (const p of paths) {
      const res = await request(app.port, p);
      assert.equal(res.status, 404, `unexpected status for ${p}`);
      assert.doesNotMatch(res.body.toString(), /TOP_SECRET/, `leaked secret for ${p}`);
    }
    const malformed = await request(app.port, '/%E0%A4%A');
    assert.equal(malformed.status, 400);
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_compression_negotiation_and_vary', async () => {
  const { tmp, root } = makeFixture();
  const app = await startServer(root);
  try {
    const br = await request(app.port, '/', { headers: { 'Accept-Encoding': 'br' } });
    assert.equal(br.headers['content-encoding'], 'br');
    assert.match(br.headers.vary, /Accept-Encoding/);
    assert.match(zlib.brotliDecompressSync(br.body).toString(), /INDEX_A/);

    const gz = await request(app.port, '/assets/plain.css', {
      headers: { 'Accept-Encoding': 'gzip' },
    });
    assert.equal(gz.headers['content-encoding'], 'gzip');
    assert.match(gz.headers.vary, /Accept-Encoding/);
    assert.match(zlib.gunzipSync(gz.body).toString(), /color: red/);

    const refused = await request(app.port, '/', {
      headers: { 'Accept-Encoding': 'gzip;q=0' },
    });
    assert.equal(refused.headers['content-encoding'], undefined);
    assert.match(refused.body.toString(), /INDEX_A/);

    const identity = await request(app.port, '/', {
      headers: { 'Accept-Encoding': 'identity' },
    });
    assert.equal(identity.headers['content-encoding'], undefined);
    assert.match(identity.body.toString(), /INDEX_A/);

    const brAgain = await request(app.port, '/', { headers: { 'Accept-Encoding': 'br' } });
    assert.equal(brAgain.headers.etag, br.headers.etag);

    const head = await request(app.port, '/', {
      method: 'HEAD',
      headers: { 'Accept-Encoding': 'br' },
    });
    assert.equal(head.headers['content-encoding'], 'br');
    assert.equal(head.body.length, 0);
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_large_brotli_response_does_not_block_event_loop', async () => {
  const { tmp, root } = makeFixture();
  const big = crypto.randomBytes(2 * 1024 * 1024);
  fs.writeFileSync(path.join(root, 'assets', 'big.a1b2c3d4.js'), big);
  const app = await startServer(root);
  try {
    const started = Date.now();
    const res = await request(app.port, '/assets/big.a1b2c3d4.js', {
      headers: { 'Accept-Encoding': 'br' },
    });
    const elapsed = Date.now() - started;
    assert.equal(res.status, 200);
    assert.equal(res.headers['content-encoding'], 'br');
    assert.ok(zlib.brotliDecompressSync(res.body).equals(big));
    assert.ok(elapsed < 800, `cold brotli compression blocked for ${elapsed}ms`);
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_cache_headers_etag_and_304', async () => {
  const { tmp, root } = makeFixture();
  const app = await startServer(root);
  try {
    const html = await request(app.port, '/');
    assert.equal(html.headers['cache-control'], 'no-cache');
    assert.ok(html.headers.etag);

    const js = await request(app.port, '/assets/app.3f2a1b2c.min.js');
    assert.equal(js.headers['cache-control'], 'public, max-age=31536000, immutable');
    assert.ok(js.headers.etag);

    const css = await request(app.port, '/assets/plain.css');
    assert.equal(css.headers['cache-control'], 'public, max-age=3600');
    assert.ok(css.headers.etag);

    const notModified = await request(app.port, '/assets/plain.css', {
      headers: { 'If-None-Match': css.headers.etag },
    });
    assert.equal(notModified.status, 304);
    assert.equal(notModified.body.length, 0);
    assert.equal(notModified.headers.etag, css.headers.etag);
    assert.equal(notModified.headers['cache-control'], 'public, max-age=3600');

    fs.writeFileSync(path.join(root, 'assets', 'plain.css'), 'body { color: blue; }');
    const changed = await request(app.port, '/assets/plain.css');
    assert.notEqual(changed.headers.etag, css.headers.etag);
    const oldTag = await request(app.port, '/assets/plain.css', {
      headers: { 'If-None-Match': css.headers.etag },
    });
    assert.equal(oldTag.status, 200);
    assert.match(oldTag.body.toString(), /color: blue/);
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_follows_current_symlink_swap_without_restart', async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'yunbot-docs-swap-'));
  const releases = path.join(tmp, 'releases');
  fs.mkdirSync(path.join(releases, 'a'), { recursive: true });
  fs.mkdirSync(path.join(releases, 'b'), { recursive: true });
  fs.writeFileSync(path.join(releases, 'a', 'index.html'), 'SITE_A');
  fs.writeFileSync(path.join(releases, 'b', 'index.html'), 'SITE_B');
  fs.symlinkSync(path.join('releases', 'a'), path.join(tmp, 'current'));
  const app = await startServer(path.join(tmp, 'current'));
  try {
    const first = await request(app.port, '/');
    assert.equal(first.body.toString(), 'SITE_A');

    const next = path.join(tmp, 'current.next');
    fs.symlinkSync(path.join('releases', 'b'), next);
    fs.renameSync(next, path.join(tmp, 'current'));

    const second = await request(app.port, '/');
    assert.equal(second.body.toString(), 'SITE_B');
  } finally {
    await app.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('test_cli_sigterm_graceful', async () => {
  const { tmp, root } = makeFixture();
  const port = await getFreePort();
  const child = spawn(process.execPath, [SERVER_ENTRY], {
    env: { ...process.env, HOST: '127.0.0.1', PORT: String(port), DOC_ROOT: root },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  let output = '';
  child.stdout.on('data', (chunk) => { output += chunk.toString(); });
  child.stderr.on('data', (chunk) => { output += chunk.toString(); });

  try {
    let ready = false;
    for (let i = 0; i < 60; i += 1) {
      try {
        const res = await request(port, '/healthz');
        if (res.status === 200 && res.body.toString() === 'yunbot-docs ok') {
          ready = true;
          break;
        }
      } catch {
        // server not listening yet
      }
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    assert.ok(ready, `CLI did not become ready: ${output}`);
    assert.match(output, new RegExp(`yunbot-docs listening on http://127\\.0\\.0\\.1:${port}`));

    const exited = new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('CLI did not exit after SIGTERM')), 3000);
      child.once('exit', (code, signal) => {
        clearTimeout(timer);
        resolve({ code, signal });
      });
    });
    child.kill('SIGTERM');
    const { code, signal } = await exited;
    assert.equal(signal, null);
    assert.equal(code, 0);
  } finally {
    if (child.exitCode === null && child.signalCode === null) {
      child.kill('SIGKILL');
    }
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
