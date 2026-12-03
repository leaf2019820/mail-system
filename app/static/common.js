/* 管理后台公共逻辑：会话管理 + 请求封装 + 工具函数。
 * 通过 /static/common.js 引入，挂在 window.MailAuth 上。
 */
(function () {
  const TOKEN_KEY = "mail_admin_token";
  const EXP_KEY = "mail_admin_exp";

  function getToken() {
    const token = localStorage.getItem(TOKEN_KEY) || "";
    const exp = parseInt(localStorage.getItem(EXP_KEY) || "0", 10);
    if (!token || Date.now() >= exp) {
      clearToken();
      return "";
    }
    return token;
  }

  function setToken(token, expiresIn) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(EXP_KEY, String(Date.now() + expiresIn * 1000));
  }

  function clearToken() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(EXP_KEY);
  }

  function expiresAt() {
    return parseInt(localStorage.getItem(EXP_KEY) || "0", 10);
  }

  // 统一请求：自动带 Bearer，401 时清 token 并回首页
  async function authFetch(url, options) {
    const opts = options || {};
    const headers = Object.assign({}, opts.headers || {});
    const token = getToken();
    if (token) headers["Authorization"] = "Bearer " + token;
    const res = await fetch(url, Object.assign({}, opts, { headers }));
    if (res.status === 401) {
      clearToken();
      if (location.pathname !== "/") {
        location.href = "/";
      }
      throw new Error("未登录或会话已过期");
    }
    return res;
  }

  async function login(adminKey) {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ admin_key: adminKey }),
    });
    let data = {};
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      throw new Error(data.detail || "登录失败");
    }
    setToken(data.token, data.expires_in);
    return data;
  }

  async function logout() {
    try { await authFetch("/api/auth/logout", { method: "POST" }); } catch (e) {}
    clearToken();
    location.href = "/";
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function fmtTime(v) {
    if (!v) return "";
    const d = new Date(v);
    if (isNaN(d.getTime())) return String(v);
    const p = function (n) { return String(n).padStart(2, "0"); };
    return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) +
      " " + p(d.getHours()) + ":" + p(d.getMinutes());
  }

  window.MailAuth = {
    getToken: getToken,
    setToken: setToken,
    clearToken: clearToken,
    expiresAt: expiresAt,
    authFetch: authFetch,
    login: login,
    logout: logout,
    esc: esc,
    fmtTime: fmtTime,
  };
})();
