// One service-account request. No HTTP listener; stdin and stdout only.
const SteamUser = require("steam-user");
const GlobalOffensive = require("globaloffensive");
const { decodeMatchShareCode } = require("csgo-sharecode");
function extract(matches, id) {
  const m = matches.find((m) => String(m.matchid) === String(id));
  if (!m) return null;
  const rounds = [...(m.roundstatsall || [])].reverse();
  const last = [...rounds, m.roundstats_legacy].find(r => /^https?:/.test(r?.map)) || rounds[0] || m.roundstats_legacy;
  return {
    id: String(id),
    played: m.matchtime || null,
    url: last?.map || null,
  };
}
function details(shareCode) {
  const code = decodeMatchShareCode(shareCode);
  return {
    matchId: code.matchId.toString(),
    outcomeId: code.reservationId.toString(),
    token: code.tvPort,
  };
}
module.exports = { extract, details };
if (require.main === module) {
  const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
  const code = details(input.code);
  const user = new SteamUser({
    autoRelogin: false,
    dataDirectory: null,
    enablePicsCache: false,
  });
  const gc = new GlobalOffensive(user);
  const exit = () => process.exit(2);
  setTimeout(exit, 48000);
  user.on("error", (e) => process.exit([5, 15, 63, 65].includes(e.eresult) ? 3 : 2));
  user.on("steamGuard", () => process.exit(3));
  user.once("loggedOn", () => {
    if (
      user.steamID.getSteamID64() !== input.service ||
      input.service === input.player
    )
      process.exit(3);
    user.gamesPlayed([730]);
  });
  gc.once("connectedToGC", () => gc.requestGame(code));
  gc.on("matchList", (matches) => {
    const data = extract(matches, code.matchId);
    if (!data) return;
    if (!data.url || !/^https?:/.test(data.url)) return exit();
    user.logOff();
    process.stdout.write(JSON.stringify(data), () => process.exit(0));
  });
  user.logOn({ refreshToken: input.refresh });
}
