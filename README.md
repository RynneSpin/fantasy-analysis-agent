# ESPN Fantasy Football Season Recap Generator

An intelligent agent that fetches data from your ESPN Fantasy Football league and generates comprehensive season recaps with stats, insights, and analysis.

## Features

### 🏆 Season Recap
- **Complete Season Analysis**: Comprehensive statistics for all 18 weeks (regular season + playoffs)
- **Playoff Support**: Distinguishes between regular season (weeks 1-14) and playoffs (weeks 15-17)
- **Final Standings**: Shows playoff results with champion ranked #1
- **Team-by-Team Breakdown**: Detailed stats, records, and performance trends for each team

### 📊 Advanced Analytics
- **Roster Optimization Analysis**:
  - Best lineup optimizer (actual vs optimal scoring each week)
  - Points left on bench tracking
  - Biggest lineup blunders (should-have-started decisions)
  - Season-long optimization percentages

- **Performance Metrics**:
  - Season high/low scores
  - Most consistent vs most volatile teams
  - Win/loss streaks
  - Head-to-head records

### 📈 Visualization
- **Weekly Scoring Trends**: ASCII charts showing team performance over time
- **Comparison Tables**: Side-by-side team statistics
- **Head-to-Head Matrix**: Complete matchup results grid

### 🎨 Output Formats
- **Simple Format**: Clean, readable text recap
- **Enhanced Format**: Detailed analysis with ASCII tables and charts

## Installation

### Prerequisites
- Python 3.8+
- ESPN Fantasy Football league (public or private)

### Setup

1. **Clone the repository**:
```bash
git clone <repository-url>
cd fantasy-analysis-agent
```

2. **Create virtual environment**:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install requests python-dotenv
```

4. **Configure environment variables**:

Create a `.env` file in the project root:
```bash
# For private leagues only
ESPN_SWID={YOUR_SWID_COOKIE}
ESPN_S2=YOUR_ESPN_S2_COOKIE
```

### Getting ESPN Cookies (for Private Leagues)

If your league is private, you'll need to extract cookies from your browser:

1. Log in to ESPN Fantasy Football in your browser
2. Open Developer Tools (F12)
3. Go to Application/Storage → Cookies → `espn.com`
4. Find and copy:
   - `SWID` (looks like `{XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX}`)
   - `espn_s2` (long string)
5. Add to `.env` file

**Note**: Public leagues don't require cookies.

## Configuration

Update the league settings in `fantasy-recap-agent.py` (lines 1892-1894):

```python
LEAGUE_ID = "363044175"  # Your ESPN league ID (found in URL)
SEASON = 2025            # Current season year
```

To find your League ID:
- Go to your league page on ESPN
- Look at the URL: `https://fantasy.espn.com/football/league?leagueId=XXXXXX`
- Copy the number after `leagueId=`

## Usage

### Generate Full Season Recap

```bash
python fantasy-recap-agent.py --season
```

This generates two files:
- `season_recap.txt` - Simple, clean format
- `season_recap_detailed.txt` - Enhanced format with tables and charts

### Generate Weekly Recap

```bash
# Current week
python fantasy-recap-agent.py

# Specific week
python fantasy-recap-agent.py 5
```

### Custom Week Range

```bash
# First 12 weeks only
python fantasy-recap-agent.py --season --weeks 12
```

### API Testing Tools

Test ESPN API for data availability:

```bash
# Basic transaction API test
python fantasy-recap-agent.py --test-api

# Comprehensive endpoint search
python fantasy-recap-agent.py --test-api-deep

# Inspect transaction data structure
python fantasy-recap-agent.py --inspect-transactions

# Fetch all transactions
python fantasy-recap-agent.py --fetch-transactions
```

## Output Examples

### Season Recap (Simple Format)

```
🏈 **GiveCampus Orange - 2025 Season Recap (Weeks 1-18)** 🏈
============================================================

🏆 **FINAL SEASON STANDINGS** 🏆
 1. Hot Chubb Time Machine (Michael Weingarth) - 6-8 - 1926.2 PF
 2. Nifty Swifties (Margie Hamlin) - 12-2 - 1811.8 PF
 3. Broncos: A New Hope (Kaylen Merritt) - 10-4 - 1667.8 PF
...

🏆 **PLAYOFF RESULTS** 🏆
Regular Season Champion: Nifty Swifties (12-2)
Playoff Champion: Hot Chubb Time Machine (3-0 in playoffs)

📊 **ROSTER MANAGEMENT AWARDS** 📊

🎯 **Best Lineup Optimizer**: Nifty Swifties
   - Average Optimization: 91.2%
   - Averaged 111.7 actual vs 122.7 optimal
   - Only 11.0 pts/week left on bench

🪑 **Worst Bench Regret**: Hot Chubb Time Machine
   - Total: 362.0 pts left on bench all season
   - With optimal lineups: 1926.2 → 2288.2 pts
   - Could have scored 21.3 more PPG

💀 **Biggest Lineup Blunder**:
   - Bye Swifties Bye (Week 15)
   - Started: Cowboys D/ST (1.0 pts)
   - Benched: Trevor Lawrence (44.3 pts)
   - Cost: 43.3 pts
```

### Enhanced Format Features

- Season statistics comparison table
- Weekly scoring trends (ASCII charts)
- Head-to-head results matrix
- Season awards and superlatives
- Detailed commentary

## Project Structure

```
fantasy-analysis-agent/
├── fantasy-recap-agent.py    # Main script
├── .env                       # Environment variables (private leagues)
├── season_recap.txt          # Generated simple recap
├── season_recap_detailed.txt # Generated enhanced recap
├── venv/                     # Virtual environment
└── README.md                 # This file
```

## Key Features Explained

### Playoff Support
- Weeks 1-14: Regular season
- Weeks 15-17: Playoffs
- Final standings based on playoff results (champion ranked #1)

### Roster Optimization
The script calculates the optimal lineup for each team each week using a greedy algorithm:
1. Fills required positions with highest-scoring eligible players
2. Assigns best remaining player to FLEX slot
3. Compares actual vs optimal scoring
4. Tracks "bench regret" (points left on bench)

Standard lineup: 1 QB, 2 RB, 2 WR, 1 TE, 1 FLEX, 1 K, 1 DST

### Team Name Display
Teams are displayed by their full team names (e.g., "How I Kmet Your Mother") rather than ESPN usernames, with manager names in parentheses.

## Troubleshooting

### "HTTP 403 Forbidden"
- For private leagues: Verify your ESPN cookies are correct and not expired
- Cookies expire after ~2 weeks; you may need to refresh them

### "Week number must be between 1 and 18"
- The script supports weeks 1-18 (includes playoffs)
- Check that you're requesting a valid week

### "Season not complete"
- The script checks if enough weeks have been played
- For testing, you can reduce `--weeks` parameter

### No Transaction Data Found
- Transaction data is limited to currently rostered players
- The ESPN API doesn't expose full historical transaction data
- This is a known limitation of the ESPN Fantasy API

### Rate Limiting
- The script includes 0.5s delays between API calls to avoid rate limits
- Full season recap takes ~2-3 minutes due to these delays

## Performance

- **Full Season Recap**: ~2-3 minutes (18 weeks × ~0.5s per API call)
- **Single Week Recap**: ~2-5 seconds
- **API Tests**: 1-2 minutes for comprehensive search

## Requirements

- Python 3.8+
- `requests` - HTTP library for API calls
- `python-dotenv` - Environment variable management

## Future Enhancements

Potential features for future development:
- Trade analysis (if ESPN API support improves)
- Historical season comparisons
- Playoff bracket visualization
- Custom scoring formats
- Email/Slack notifications
- Web dashboard

## Contributing

Feel free to submit issues or pull requests for:
- Bug fixes
- New features
- Documentation improvements
- Performance optimizations

## License

MIT License - Feel free to use and modify for your fantasy football league!

## Acknowledgments

Built with the unofficial ESPN Fantasy Football API. All team names, player names, and statistics are property of ESPN and the NFL.

---

**Enjoy your fantasy football season recaps! 🏈**
