// Used only for a reviewed final standings table without a submission feed.
// The PDF records attempts and solve minutes, but no failed-attempt times.
function applyFinalTable(rank) {
  for (const p of rank.contest.problems) {
    p.statistics.firstMinute = null;
    p.statistics.lastMinute = null;
  }
  // The padded IDs encode the PDF row order, including its tie-breaks.
  rank.teams.sort((a, b) => a.id.localeCompare(b.id));
  for (const team of rank.teams) {
    team.standing.cells.forEach((cell, index) => {
      if (!cell) return;
      const stats = team.problemStatistics[index];
      const totals = stats.problem.statistics;
      stats.isSubmitted = true;
      stats.totalCount = cell.attempts;
      stats.isSolved = cell.minute !== null;
      stats.failedCount = cell.attempts - Number(stats.isSolved);
      totals.submittedNum += cell.attempts;
      totals.rejectedNum += stats.failedCount;
      if (!stats.isSolved) return;
      stats.solvedTimestamp = stats.lastSubmitTimestamp = 60 * cell.minute;
      stats.isFirstSolved = cell.first;
      totals.acceptedNum++;
      totals.attemptedNum += cell.attempts;
      totals.firstMinute = Math.min(totals.firstMinute ?? Infinity, cell.minute);
      totals.lastMinute = Math.max(totals.lastMinute ?? 0, cell.minute);
    });
    team.calcSolvedData(rank.contest.options);
  }
  rank.buildTeamRank();
}
