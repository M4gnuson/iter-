const assert = require("node:assert/strict");
const { extract } = require("./index.cjs");
const id = 9007199254740997n;
const msg = {
  matchid: String(id),
  matchtime: 1710000000,
  roundstatsall: [{ map: "old" }, { map: "current" }],
};
assert.equal(extract([msg], id + 1n), null);
assert.deepEqual(extract([msg], id), {
  id: String(id),
  played: 1710000000,
  url: "current",
});
assert.equal(extract([{ matchid: id }], id).url, null);
