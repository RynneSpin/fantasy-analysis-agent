# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ESPN Fantasy Football Recap Agent - A Python script that fetches ESPN fantasy football league data and generates:
- **Weekly Recaps**: Comprehensive weekly summaries with stats, highlights, and commentary
- **Season Recaps**: Full season analysis with team performance trends, consistency metrics, and awards

## Development Setup

### Environment Setup
```bash
# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install requests python-dotenv anthropic
```

### Running the Script
```bash
# Weekly recaps - using run.sh (activates venv automatically)
./run.sh                 # Current week
./run.sh 5              # Specific week number

# Season recap - using run.sh
./run.sh --season        # Full 17-week season recap

# Direct execution (weekly recap)
source venv/bin/activate
python fantasy-recap-agent.py        # Current week
python fantasy-recap-agent.py 5      # Specific week number

# Direct execution (season recap)
python fantasy-recap-agent.py --season              # Full 17-week season
python fantasy-recap-agent.py --season --weeks 14   # First 14 weeks
```

## Configuration

### Environment Variables (.env)
The script requires these environment variables:
- `CLAUDE_API_KEY` - Anthropic API key for Claude integration
- `ESPN_SWID` - ESPN cookie for private leagues (format: `{GUID}`)
- `ESPN_S2` - ESPN cookie for private leagues (long auth token)

### League Configuration
Hardcoded in `fantasy-recap-agent.py:650-651`:
- `LEAGUE_ID` - ESPN league ID from fantasy URL
- `SEASON` - NFL season year (currently 2025)

## Architecture

### Core Components

**ESPNFantasyAgent** (main class)
- Fetches data from ESPN Fantasy Football API using `lm-api-reads.fantasy.espn.com`
- Handles both public and private leagues (via cookies)
- Rate limits API calls with 0.5s delays
- Generates comprehensive weekly recaps

**Data Models** (dataclasses)
- `PlayerPerformance` - Individual player stats and projection data
- `TeamStats` - Team roster, record, and scoring information
- `MatchupResult` - Weekly head-to-head matchup details
- `WeeklyPerformance` - Single week performance snapshot (for season analysis)
- `SeasonTeamStats` - Comprehensive season-long statistics with trends and streaks

### API Integration Pattern

The script uses ESPN's undocumented fantasy API:
- Base URL: `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/segments/0/leagues/{league_id}`
- Requires User-Agent header to avoid 403 errors
- Private leagues need SWID and espn_s2 cookies
- Uses query parameters `view=mMatchup,mRoster,mSettings,mTeam` for different data types

### Key Methods

**Data Fetching**
- `get_current_week()` - Determines current NFL week from API or calculation
- `get_league_info()` - Fetches league settings and configuration
- `get_matchups(week)` - Gets all matchups for a specific week with roster data
- `get_teams()` - Retrieves team names, owners, records, and standings
- `get_nfl_headlines(week)` - Fetches NFL news from ESPN public API

**Data Processing**
- `parse_roster(roster_data, week)` - Extracts starting/bench players from raw roster data
- Maps ESPN position IDs to readable names (QB, RB, WR, TE, K, D/ST, FLEX, BENCH)
- Maps NFL team IDs to abbreviations (ATL, BUF, etc.)
- Handles missing stats gracefully with fallback to most recent data

**Weekly Output Generation**
- `generate_recap(week)` - Main orchestration method that produces full weekly recap
- `_generate_performance_analysis()` - Player stats, top performers, disappointments, position averages
- `_generate_enhanced_commentary()` - Insights, bench regrets, weekly wisdom

**Season Analysis** (new)
- `collect_season_data(weeks)` - Collects matchup data for all weeks of the season
- `calculate_season_stats(team_performances, teams_info)` - Calculates comprehensive season statistics
- `generate_season_recap(weeks)` - Main orchestration method for season recap (returns tuple of simple and enhanced formats)
- `generate_scoring_trend_chart()` - ASCII line chart showing week-by-week scoring trends
- `generate_comparison_table()` - ASCII table comparing all teams' season stats
- `_generate_simple_season_recap()` - Simple text format season recap
- `_generate_enhanced_season_recap()` - Enhanced format with ASCII tables and charts
- `_generate_h2h_matrix()` - Head-to-head matchup results matrix
- `_generate_season_awards()` - Season awards and superlatives
- `_generate_season_commentary()` - Narrative commentary about the season

### Weekly Recap Structure

Generated recaps include:
1. NFL Headlines (from ESPN public API)
2. League Standings (sorted by wins, then points)
3. Week Highlights (high/low scores, margins)
4. Detailed Matchup Breakdown (lineups, scores, bench analysis)
5. Player Performance Analysis (top performers, disappointments, position averages)
6. Week Insights & Commentary (patterns, bench regrets, wisdom)

### Season Recap Structure

Season recaps include two formats:

**Simple Format** (`season_recap.txt`):
1. Final Season Standings (sorted by final standing)
2. Season Highlights (high/low scores, most consistent/volatile teams)
3. Team-by-Team Analysis (record, scoring stats, best/worst weeks, streaks)
4. Season Commentary (championship narrative, consistency analysis, streaks)

**Enhanced Format** (`season_recap_detailed.txt`):
1. Season Statistics Comparison Table (ASCII table with rank, team, record, averages, std dev, streak)
2. Weekly Scoring Trends (ASCII line charts for each team showing week-by-week performance)
3. Head-to-Head Results Matrix (win-loss records for all team pairings)
4. Season Awards (champion, highest scorer, most consistent, boom-or-bust, best/worst streaks)
5. Season Commentary (same as simple format)

**Key Statistics Calculated**:
- Scoring consistency (standard deviation of weekly scores)
- Win/loss streaks (current, longest win streak, longest loss streak)
- Peak and trough weeks (highest and lowest scoring weeks)
- Average points per game
- Head-to-head records

### Output

**Weekly Recaps**:
- Printed to console
- Saved to `week_{N}_recap.txt` files in the project root
- Formatted with markdown-style headers and emoji indicators

**Season Recaps**:
- Simple format printed to console and saved to `season_recap.txt`
- Enhanced format saved to `season_recap_detailed.txt`
- Includes ASCII tables and charts for visual data representation
- Validates season completion (requires all 17 weeks played)

## ESPN API Data Structures

### Position IDs
- 0: QB, 2: RB, 4: WR, 6: TE, 16: D/ST, 17: K
- 20: BENCH, 21: IR, 23: FLEX

### Roster Entry Structure
```python
entry = {
    'lineupSlotId': int,  # Position slot (see above)
    'playerPoolEntry': {
        'player': {
            'fullName': str,
            'defaultPositionId': int,
            'proTeamId': int,  # NFL team
            'stats': [
                {
                    'scoringPeriodId': int,  # Week number
                    'appliedTotal': float,   # Actual points
                    'projectedPointTotal': float,
                    'stats': {}  # Raw stat breakdown
                }
            ]
        },
        'appliedStatTotal': float  # Current points for this roster entry
    }
}
```

### Matchup Structure
The API returns matchups with `rosterForMatchupPeriod.entries` containing full roster data for each team.

## Error Handling

The script includes defensive programming for:
- HTML responses instead of JSON (indicates auth issues)
- Missing stats for specific weeks (falls back to most recent)
- Missing player/team data (uses "Unknown" defaults)
- API rate limiting (0.5s delays between calls)
- Failed NFL headlines fetch (graceful degradation)
