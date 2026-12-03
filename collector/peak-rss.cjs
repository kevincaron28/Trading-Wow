// Preloaded with `node --require ./collector/peak-rss.cjs` (collector/memory-check.sh): prints the process's peak
// memory (resident set) on exit, as "PEAK_RSS_MB <n>" on stderr.
process.on("exit", () => process.stderr.write(`PEAK_RSS_MB ${Math.round(process.resourceUsage().maxRSS / 1024)}\n`));
