const LABELS = {
  role: { admin: "管理员", reviewer: "审核员", viewer: "查看人" },
  severity: { red: "红线", black: "黑线", gray: "灰区" },
  risk_level: { high: "高", medium: "中", low: "低" },
  decision: {
    pass: "放行",
    reject: "拒绝",
    manual_review: "人工复核",
  },
  decision_source: {
    redline: "红黑线否决",
    auto_pass: "自动放行",
    llm: "大模型审议",
    llm_degraded: "模型降级·转人工",
    code: "规则引擎",
  },
  case_status: {
    pending: "待审核",
    reviewing: "审核中",
    approved: "已通过",
    rejected: "已拒绝",
    resolved: "已结案",
    todo: "待办",
  },
  review_result: { approved: "通过", rejected: "拒绝" },
  event_type: {
    order_create: "下单",
    order_pay: "支付",
    after_sale_apply: "售后申请",
    logistics_complaint: "物流投诉",
  },
  payment_method: {
    alipay: "支付宝",
    wechat: "微信支付",
    credit_card: "信用卡",
    cod: "货到付款",
    other: "其他",
  },
  blacklist_type: {
    user_id: "用户编号",
    address_keyword: "地址关键词",
    ip_address: "IP 地址",
    device_id: "设备编号（预留）",
  },
  rule_status: { enabled: "启用", disabled: "停用" },
  blacklist_status: { active: "生效", inactive: "停用" },
  action_type: {
    approve: "通过",
    reject: "拒绝",
    comment: "备注",
  },
};

const FEATURE_CN = {
  registration_days: "注册天数",
  history_order_count: "历史订单数",
  refund_rate: "退款率",
  complaint_count: "投诉次数",
  address_count: "地址数量",
  device_change_count: "设备切换次数",
  history_high_risk_count: "历史高风险次数",
  blacklist_hit: "用户黑名单命中",
  ip_blacklist_hit: "IP 黑名单命中",
  bound_phone_count: "绑定手机数",
  last_active_days_ago: "距上次活跃天数",
  order_amount: "订单金额",
  order_item_count: "商品件数",
  address_matches_history: "地址与历史一致",
  order_hour: "下单小时",
  payment_method: "支付方式",
  discount_ratio: "折扣比例",
  order_note_length: "备注长度",
  is_promotion_period: "是否大促期",
  logistics_method: "物流方式",
  is_cross_border: "是否跨境",
  address_match_score: "地址匹配分",
  address_user_count: "同址用户数",
  address_change_count: "地址变更次数",
  address_history_risk_count: "地址历史风险",
  gps_address_deviation: "定位偏差",
  address_blacklist_hit: "地址黑名单命中",
};

function label(group, key, fallback) {
  if (key == null || key === "") return fallback || "—";
  const map = LABELS[group] || {};
  return map[key] || fallback || String(key);
}

function getRole() {
  return localStorage.getItem("x_role") || "admin";
}

function setRole(role) {
  localStorage.setItem("x_role", role);
}

async function api(path, options = {}) {
  const headers = Object.assign(
    { "Content-Type": "application/json", "X-Role": getRole() },
    options.headers || {}
  );
  const res = await fetch(path, { ...options, headers });
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const msg = data.detail || JSON.stringify(data);
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

function uid(prefix) {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function decisionTagClass(decision) {
  if (decision === "pass") return "ok";
  if (decision === "reject") return "bad";
  return "warn";
}

function renderCheckResult(data) {
  const hits = data.rule_hits || [];
  const feats = data.feature_snapshot || {};
  const hitRows = hits.length
    ? hits
        .map(
          (h) => `<tr>
      <td>${escapeHtml(h.rule_name || "")}</td>
      <td><span class="tag ${escapeHtml(h.severity || "gray")}">${escapeHtml(label("severity", h.severity))}</span></td>
      <td>${escapeHtml(h.hit_score)}</td>
      <td>${escapeHtml(h.hit_message || "")}</td>
    </tr>`
        )
        .join("")
    : `<tr><td colspan="4" class="empty">未命中规则</td></tr>`;

  const featItems = Object.entries(feats)
    .slice(0, 18)
    .map(([k, v]) => {
      let val = v;
      if (typeof v === "boolean") val = v ? "是" : "否";
      if (k === "payment_method") val = label("payment_method", v, v);
      return `<div class="kv"><b>${escapeHtml(FEATURE_CN[k] || k)}</b>${escapeHtml(val)}</div>`;
    })
    .join("");

  return `
  <div class="result-card">
    <div class="result-summary">
      <div class="cell"><span>系统建议</span><strong><span class="tag ${decisionTagClass(data.decision)}">${escapeHtml(label("decision", data.decision))}</span></strong></div>
      <div class="cell"><span>风险等级</span><strong><span class="tag ${escapeHtml(data.risk_level || "")}">${escapeHtml(label("risk_level", data.risk_level))}</span></strong></div>
      <div class="cell"><span>风险分数</span><strong>${escapeHtml(data.risk_score)}</strong></div>
      <div class="cell"><span>决策来源</span><strong>${escapeHtml(label("decision_source", data.decision_source))}</strong></div>
      <div class="cell"><span>评估编号</span><strong>${escapeHtml(data.assessment_id)}</strong></div>
      <div class="cell"><span>案件编号</span><strong>${data.case_id ? escapeHtml(data.case_id) : "未建案"}</strong></div>
    </div>
    ${data.idempotent ? `<p class="hint">本次为幂等返回：相同来源编号，未重复计分。</p>` : ""}
    ${data.llm_hint ? `<p class="hint"><b>模型说明：</b>${escapeHtml(data.llm_hint)}</p>` : ""}
    <div>
      <h3 style="margin:0 0 0.6rem;font-size:0.98rem">命中规则</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>规则</th><th>层级</th><th>分值</th><th>原因</th></tr></thead>
        <tbody>${hitRows}</tbody>
      </table></div>
    </div>
    <div>
      <h3 style="margin:0 0 0.6rem;font-size:0.98rem">特征摘要</h3>
      <div class="kv-grid">${featItems || '<div class="empty">暂无特征</div>'}</div>
    </div>
  </div>`;
}

document.addEventListener("DOMContentLoaded", () => {
  const path = location.pathname.replace(/\/$/, "") || "/ui";
  document.querySelectorAll("nav a[data-nav]").forEach((a) => {
    const key = a.getAttribute("data-nav");
    if (path === key || path.startsWith(key + "/")) a.classList.add("active");
  });

  const sel = document.getElementById("roleSelect");
  if (!sel) return;
  const saved = getRole();
  sel.value = saved;
  document.documentElement.dataset.role = saved;
  sel.addEventListener("change", () => {
    setRole(sel.value);
    document.documentElement.dataset.role = sel.value;
  });
});
