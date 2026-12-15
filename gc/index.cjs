// One service-account request. No HTTP listener; stdin and stdout only.
const SteamUser = require("steam-user");
const GlobalOffensive = require("globaloffensive");
const { decodeMatchShareCode } = require("csgo-sharecode");
function extract(matches, id) {
  const m = matches.find((m) => String(m.matchid) === String(id));
  if (!m) return null;
  const last = m.roundstatsall?.at(-1) ?? m.roundstats_legacy;
  return {
    id: String(id),
    played: m.matchtime || null,
    url: last?.map || null,
  };
}
module.exports = { extract };
if (require.main === module) {
  const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
  const code = decodeMatchShareCode(input.code);
  const user = new SteamUser({
    autoRelogin: false,
    dataDirectory: null,
    enablePicsCache: false,
  });
  const gc = new GlobalOffensive(user);
  const exit = () => process.exit(2);
  setTimeout(exit, 48000);
  user.on("error", exit);
  user.on("steamGuard", exit);
  user.once("loggedOn", () => {
    if (
      user.steamID.getSteamID64() !== input.service ||
      input.service === input.player
    )
      exit();
    user.gamesPlayed([730]);
  });
  gc.once("connectedToGC", () =>
    gc.requestGame({
      matchId: code.matchId.toString(),
      outcomeId: code.reservationId.toString(),
      token: code.tvPort,
    }),
  );
  gc.on("matchList", (matches) => {
    const data = extract(matches, code.matchId);
    if (!data) return;
    user.logOff();
    process.stdout.write(JSON.stringify(data), () => process.exit(0));
  });
  user.logOn({ refreshToken: input.refresh });
}
