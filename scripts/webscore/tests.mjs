// Hidden behaviour tests. Not included in any prompt.
const run = async (checks) => {
  const failed = [];
  for (const [name, check] of checks) {
    try { if (!(await check())) failed.push(name); } catch { failed.push(name); }
  }
  return { passed: checks.length - failed.length, total: checks.length, failed };
};

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const info = (network, broadcast, firstHost, lastHost, usable) => ({ network, broadcast, firstHost, lastHost, usable });

function subnet(page) {
  const call = (fn, ...args) => page.evaluate(([f, a]) => window.bench[f](...a), [fn, args]);
  const is = (cidr, azure, want) => async () => {
    const got = await call("info", cidr, azure);
    return Object.entries(want).every(([k, v]) => got?.[k] === v);
  };
  return run([
    ["slash24", is("10.1.2.3/24", false, info("10.1.2.0", "10.1.2.255", "10.1.2.1", "10.1.2.254", 254))],
    ["azure24", is("10.1.2.3/24", true, info("10.1.2.0", "10.1.2.255", "10.1.2.4", "10.1.2.254", 251))],
    ["slash26", is("192.168.100.200/26", false, info("192.168.100.192", "192.168.100.255", "192.168.100.193", "192.168.100.254", 62))],
    ["slash12", is("172.16.5.9/12", false, info("172.16.0.0", "172.31.255.255", "172.16.0.1", "172.31.255.254", 1048574))],
    ["slash31", is("10.0.0.0/31", false, { usable: 2 })],
    ["slash32", is("10.0.0.7/32", false, { usable: 1 })],
    ["badOctet", async () => (await call("info", "300.1.1.1/24", false)) === null],
    ["badPrefix", async () => (await call("info", "10.0.0.0/33", false)) === null],
    ["split", async () => same(await call("split", "10.0.0.0/24", 26), ["10.0.0.0/26", "10.0.0.64/26", "10.0.0.128/26", "10.0.0.192/26"])],
    ["ipv6", async () => same(await call("info6", "2001:db8::1/64"), { network: "2001:db8::", last: "2001:db8::ffff:ffff:ffff:ffff" })],
  ]);
}

function dashboard(page) {
  const rows = () => page.locator('[data-testid="repo-row"]:visible').count();
  const filter = async (status, text) => {
    await page.selectOption("#status-filter", status);
    await page.fill("#search", text);
    await page.waitForTimeout(400);
    return rows();
  };
  return run([
    ["all", async () => (await filter("all", "")) === 12],
    ["failing", async () => (await filter("failing", "")) === 3],
    ["warning", async () => (await filter("warning", "")) === 3],
    ["search", async () => (await filter("all", "api")) === 2],
    ["combined", async () => (await filter("warning", "api")) === 1],
    ["empty", async () => (await filter("all", "zzzz")) === 0],
  ]);
}

export const tests = { "subnet-splitter": subnet, "health-dashboard": dashboard };
