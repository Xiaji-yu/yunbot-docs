module.exports = {
  apps: [{
    name: "yunbot-docs",
    script: "server/index.cjs",
    cwd: __dirname,
    exec_mode: "fork",
    instances: 1,
    autorestart: true,
    watch: false,
    max_memory_restart: "200M",
    max_restarts: 10,
    min_uptime: "20s",
    kill_timeout: 8000,
    env: {
      NODE_ENV: "production",
      HOST: "127.0.0.1",
      PORT: "4180",
      DOC_ROOT: __dirname + "/current"
    },
    out_file: __dirname + "/logs/out.log",
    error_file: __dirname + "/logs/error.log",
    merge_logs: true,
    time: true
  }]
};
