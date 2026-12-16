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
const { details } = require("./index.cjs");
assert.deepEqual(details("CSGO-DHvHt-UpKrO-Q5nZ6-FLJYV-GNwpJ"), {
  matchId: "3555711162629349001", outcomeId: "3555711162629349002", token: 41223,
});
const url = "https://replay123.valve.net/730/123456789_5678.dem.bz2";
assert.equal(extract([{ ...msg, roundstats_legacy: { map: url } }], id).url, url);
assert.equal(extract([{ ...msg, roundstatsall: [{map: url}, {map: "de_mirage"}] }], id).url, url);
