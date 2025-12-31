#!/usr/bin/env python3
"""
ESPN Fantasy Football Weekly Recap Agent

This script fetches data from your ESPN fantasy football league and generates
fun weekly recap summaries with stats, highlights, and commentary.

Requirements:
- pip install requests python-dotenv
- ESPN league must be public OR you need to provide cookies for private leagues
"""

import requests
import json
import time
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import os
from dataclasses import dataclass
from dotenv import load_dotenv
import logging

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PlayerPerformance:
    name: str
    position: str
    points: float
    projected: float
    team: str
    slot_position: str
    is_starter: bool
    stats: Dict[str, Any]

@dataclass
class TeamStats:
    team_name: str
    owner_name: str
    points_for: float
    points_against: float
    record: str
    starting_roster: List[PlayerPerformance]
    bench_roster: List[PlayerPerformance]
    standings_position: int

@dataclass
class MatchupResult:
    home_team: TeamStats
    away_team: TeamStats
    home_score: float
    away_score: float
    margin: float
    winner: TeamStats
    loser: TeamStats

@dataclass
class WeeklyPerformance:
    """Single week performance snapshot"""
    week: int
    points_for: float
    points_against: float
    won: bool
    margin: float
    opponent_name: str
    is_playoff: bool = False

@dataclass
class SeasonTeamStats:
    """Comprehensive season-long team statistics"""
    team_name: str
    owner_name: str
    wins: int
    losses: int
    ties: int
    record: str
    total_points_for: float
    total_points_against: float
    average_points_for: float
    average_points_against: float
    weekly_performances: List[WeeklyPerformance]
    highest_score: float
    highest_score_week: int
    lowest_score: float
    lowest_score_week: int
    points_std_dev: float
    consistency_rank: int
    current_streak: int
    longest_win_streak: int
    longest_loss_streak: int
    final_standing: int
    regular_season_record: str = ""
    playoff_record: str = ""
    made_playoffs: bool = False
    playoff_finish: int = 0

@dataclass
class WeeklyRosterSnapshot:
    """Complete roster snapshot for one team in one week"""
    week: int
    team_id: int
    team_name: str
    starting_roster: List['PlayerPerformance']
    bench_roster: List['PlayerPerformance']
    total_points: float
    optimal_points: float
    bench_points: float
    is_playoff: bool

@dataclass
class RosterOptimizationMetrics:
    """Lineup optimization metrics for one week"""
    week: int
    team_name: str
    actual_score: float
    optimal_score: float
    optimization_percentage: float  # actual/optimal * 100
    points_left_on_bench: float
    worst_starter: Optional['PlayerPerformance']
    best_bench_player: Optional['PlayerPerformance']

class ESPNFantasyAgent:
    def __init__(self, league_id: str, season: int = 2025, swid: str = None, espn_s2: str = None):
        
        self.league_id = league_id
        self.season = season
        self.base_url = f"https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/segments/0/leagues/{league_id}"
        
        # Headers to avoid 403 errors
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Cookies for private leagues
        self.cookies = {}
        if swid and espn_s2:
            self.cookies = {'SWID': swid, 'espn_s2': espn_s2}
    
    def _log_response(self, response: requests.Response, endpoint_name: str = "API call"):
        """Log HTTP response details for debugging."""
        logger.info(f"🌐 {endpoint_name}")
        logger.info(f"   URL: {response.url}")
        logger.info(f"   Status: {response.status_code}")
        logger.info(f"   Headers: {dict(response.headers)}")
        
        # Log response size
        content_length = len(response.content) if response.content else 0
        logger.info(f"   Response size: {content_length} bytes")
        
        # Log first 500 chars of response for debugging
        if response.text:
            preview = response.text[:500].replace('\n', ' ').replace('\r', '')
            if len(response.text) > 500:
                preview += "..."
            logger.info(f"   Response preview: {preview}")
        
        logger.info("   " + "="*50)
    
    def get_current_week(self) -> int:
        """Get the current NFL week."""
        try:
            time.sleep(0.5)  # Rate limiting
            response = requests.get(f"{self.base_url}?view=mSettings", headers=self.headers, cookies=self.cookies)
            self._log_response(response, "Get Current Week")
            response.raise_for_status()
            data = response.json()
            return data['scoringPeriodId']
        except:
            # Fallback to calculating based on season start
            season_start = datetime(2024, 9, 5)  # Approximate NFL season start
            weeks_elapsed = (datetime.now() - season_start).days // 7 + 1
            return min(max(weeks_elapsed, 1), 18)
    
    def get_league_info(self) -> Dict[str, Any]:
        """Fetch basic league information."""
        try:
            time.sleep(0.5)  # Rate limiting
            response = requests.get(f"{self.base_url}?view=mSettings", headers=self.headers, cookies=self.cookies)
            self._log_response(response, "Get League Info")
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch league info: {e}")
    
    def get_matchups(self, week: int) -> List[Dict[str, Any]]:
        """Get matchups for a specific week."""
        try:
            time.sleep(0.5)  # Rate limiting
            params = {
                'view': ['mMatchup', 'mRoster'],
                'scoringPeriodId': week
            }
            response = requests.get(self.base_url, params=params, headers=self.headers, cookies=self.cookies)
            self._log_response(response, f"Get Matchups Week {week}")
            response.raise_for_status()
            
            # Check if we got HTML instead of JSON (indicates auth issues)
            content_type = response.headers.get('content-type', '')
            if 'html' in content_type.lower() or response.text.strip().startswith('<!DOCTYPE'):
                raise Exception("Received HTML instead of JSON - league may be private and require authentication cookies (ESPN_SWID and ESPN_S2)")
            
            data = response.json()
            return data.get('schedule', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch matchups for week {week}: {e}")
        except json.JSONDecodeError as e:
            raise Exception(f"Failed to parse JSON response for week {week}: {e}")
    
    def get_teams(self) -> Dict[int, Dict[str, Any]]:
        """Get all teams in the league with detailed information."""
        try:
            time.sleep(0.5)  # Rate limiting
            response = requests.get(f"{self.base_url}?view=mTeam", headers=self.headers, cookies=self.cookies)
            self._log_response(response, "Get Teams")
            response.raise_for_status()
            data = response.json()
            
            # Get members for owner names
            members = {}
            for member in data.get('members', []):
                members[member.get('id')] = {
                    'displayName': member.get('displayName', 'Unknown'),
                    'firstName': member.get('firstName', ''),
                    'lastName': member.get('lastName', '')
                }
            
            teams = {}
            for team in data.get('teams', []):
                # Get owner info - prefer real name over ESPN username
                primary_owner = team.get('primaryOwner')
                owner_info = members.get(primary_owner, {})

                # Try to get real name first
                first_name = owner_info.get('firstName', '').strip()
                last_name = owner_info.get('lastName', '').strip()
                display_name = owner_info.get('displayName', '').strip()

                # Build owner name: prefer "First Last", fall back to displayName
                if first_name and last_name:
                    owner_name = f"{first_name} {last_name}"
                elif first_name:
                    owner_name = first_name
                elif last_name:
                    owner_name = last_name
                elif display_name and not display_name.startswith('espn') and not display_name.startswith('ESPNFAN'):
                    owner_name = display_name
                else:
                    owner_name = display_name or 'Unknown'

                # Build team name - try multiple sources
                # ESPN provides team name in 'name' field or we can construct from location + nickname
                direct_name = team.get('name', '').strip() if team.get('name') else ''
                location = team.get('location', '').strip() if team.get('location') else ''
                nickname = team.get('nickname', '').strip() if team.get('nickname') else ''
                abbrev = team.get('abbrev', '').strip() if team.get('abbrev') else ''

                # Priority: direct name > location+nickname > location/nickname > abbrev > owner name
                if direct_name:
                    team_name = direct_name
                elif location and nickname:
                    team_name = f"{location} {nickname}"
                elif location or nickname:
                    team_name = location or nickname
                elif abbrev:
                    team_name = abbrev
                else:
                    # No team name set, use owner's name
                    team_name = owner_name if owner_name != 'Unknown' else f"Team {team['id']}"
                
                # Get record
                record_data = team.get('record', {}).get('overall', {})
                wins = record_data.get('wins', 0)
                losses = record_data.get('losses', 0)
                ties = record_data.get('ties', 0)
                record = f"{wins}-{losses}" + (f"-{ties}" if ties > 0 else "")
                
                teams[team['id']] = {
                    'name': team_name,
                    'owner': owner_name,
                    'record': record,
                    'points_for': team.get('record', {}).get('overall', {}).get('pointsFor', 0),
                    'points_against': team.get('record', {}).get('overall', {}).get('pointsAgainst', 0),
                    'standing': team.get('rankCalculatedFinal', team.get('playoffSeed', 0))
                }
            return teams
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch teams: {e}")
    
    def parse_roster(self, roster_data: List[Dict], week: int) -> tuple[List[PlayerPerformance], List[PlayerPerformance]]:
        """Parse roster data into starting and bench PlayerPerformance objects."""
        starting_players = []
        bench_players = []
        
        logger.info(f"Parsing roster with {len(roster_data)} entries for week {week}")
        
        position_map = {0: 'QB', 1: 'TQB', 2: 'RB', 3: 'RB/WR', 4: 'WR', 5: 'WR/TE', 6: 'TE', 
                       16: 'D/ST', 17: 'K', 20: 'BENCH', 21: 'IR', 23: 'FLEX'}
        
        # NFL team abbreviations map
        nfl_teams = {1: 'ATL', 2: 'BUF', 3: 'CHI', 4: 'CIN', 5: 'CLE', 6: 'DAL', 7: 'DEN', 8: 'DET',
                     9: 'GB', 10: 'TEN', 11: 'IND', 12: 'KC', 13: 'LV', 14: 'LAR', 15: 'MIA', 16: 'MIN',
                     17: 'NE', 18: 'NO', 19: 'NYG', 20: 'NYJ', 21: 'PHI', 22: 'ARI', 23: 'PIT', 24: 'LAC',
                     25: 'SF', 26: 'SEA', 27: 'TB', 28: 'WSH', 29: 'CAR', 30: 'JAX', 33: 'BAL', 34: 'HOU'}
        
        for entry in roster_data:
            player_info = entry.get('playerPoolEntry', {}).get('player', {})
            stats = entry.get('playerPoolEntry', {}).get('player', {}).get('stats', [])
            
            # Get current week stats - look for the most recent scoring period if exact week not found
            current_stats = None
            for stat in stats:
                if stat.get('scoringPeriodId') == week:
                    current_stats = stat
                    break
            
            # If no exact week match, try to find the most recent stats
            if not current_stats and stats:
                # Sort by scoring period and get most recent
                stats.sort(key=lambda x: x.get('scoringPeriodId', 0), reverse=True)
                current_stats = stats[0] if stats else None
            
            if not current_stats:
                current_stats = {'appliedTotal': 0, 'projectedPointTotal': 0, 'stats': {}}
            
            
            lineup_slot_id = entry.get('lineupSlotId', 20)
            slot_position = position_map.get(lineup_slot_id, 'BENCH')
            is_starter = lineup_slot_id not in [20, 21]  # 20=BENCH, 21=IR
            
            # Get detailed stats
            raw_stats = current_stats.get('stats', {})
            
            # Get position name - use slot position for lineup display, actual position for analysis
            pos_names = {1: 'QB', 2: 'RB', 3: 'WR', 4: 'TE', 5: 'K', 16: 'D/ST'}
            actual_position = pos_names.get(player_info.get('defaultPositionId', 0), 'FLEX')
            
            # Get points from the correct location
            actual_points = entry.get('playerPoolEntry', {}).get('appliedStatTotal', 0)
            projected_points = current_stats.get('projectedPointTotal', 0)
            
            # Debug first few players to understand data structure change
            if len(starting_players) == 0 and len(bench_players) == 0 and actual_points == 0:
                logger.info(f"Debug Week {week}: Player {player_info.get('fullName', 'Unknown')}")
                logger.info(f"  - appliedStatTotal: {actual_points}")
                logger.info(f"  - Entry keys: {list(entry.keys())}")
                logger.info(f"  - PlayerPoolEntry keys: {list(entry.get('playerPoolEntry', {}).keys())}")
                # Check if there's a different points field
                ppe = entry.get('playerPoolEntry', {})
                for key, value in ppe.items():
                    if 'stat' in key.lower() or 'point' in key.lower():
                        logger.info(f"  - Found stat field: {key} = {value}")
            
            player = PlayerPerformance(
                name=player_info.get('fullName', 'Unknown Player'),
                position=actual_position,
                points=actual_points,
                projected=projected_points,
                team=nfl_teams.get(player_info.get('proTeamId', 0), 'FA'),
                slot_position=slot_position,
                is_starter=is_starter,
                stats=raw_stats
            )
            
            if is_starter:
                starting_players.append(player)
            else:
                bench_players.append(player)
        
        return starting_players, bench_players
    
    def get_nfl_headlines(self, week: int) -> List[str]:
        """Get NFL headlines for the week from ESPN."""
        try:
            # ESPN NFL API endpoint for news
            url = "http://site.api.espn.com/apis/site/v2/sports/football/nfl/news"
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            
            headlines = []
            for article in data.get('articles', [])[:10]:  # Get top 10 headlines
                headline = article.get('headline', '')
                description = article.get('description', '')
                if headline:
                    headlines.append(f"• {headline}")
                    if description and len(description) < 200:
                        headlines.append(f"  {description}")
                        
            return headlines[:15]  # Limit to 15 items total
        except Exception as e:
            logger.warning(f"Failed to fetch NFL headlines: {e}")
            return ["• NFL headlines unavailable"]
    
    def get_league_standings(self) -> List[Dict[str, Any]]:
        """Get current league standings."""
        try:
            teams_info = self.get_teams()
            standings = []
            
            for team_id, team_data in teams_info.items():
                standings.append({
                    'team_name': team_data['name'],
                    'owner': team_data['owner'],
                    'record': team_data['record'],
                    'points_for': team_data['points_for'],
                    'points_against': team_data['points_against'],
                    'standing': team_data['standing']
                })
            
            # Sort by wins (extract from record), then by points for
            def sort_key(team):
                wins = int(team['record'].split('-')[0])
                return (-wins, -team['points_for'])
            
            standings.sort(key=sort_key)
            
            # Add position numbers
            for i, team in enumerate(standings, 1):
                team['position'] = i
                
            return standings
        except Exception as e:
            logger.warning(f"Failed to get league standings: {e}")
            return []

    def collect_season_data(self, weeks: int = 18) -> Dict[int, List[WeeklyPerformance]]:
        """
        Collect matchup data for all weeks of the season.
        Returns dictionary mapping team_id to list of WeeklyPerformance objects.

        Args:
            weeks: Number of weeks to collect (default 17 for regular season)

        Returns:
            Dict[team_id] -> List[WeeklyPerformance]
        """
        logger.info(f"Collecting season data for {weeks} weeks...")

        # Cache teams_info once before loop to minimize API calls
        teams_info = self.get_teams()
        team_performances = {}

        for week in range(1, weeks + 1):
            logger.info(f"Fetching week {week}/{weeks}...")
            try:
                matchups = self.get_matchups(week)

                for matchup in matchups:
                    if matchup.get('matchupPeriodId') == week:
                        home_team = matchup.get('home', {})
                        away_team = matchup.get('away', {})

                        if not home_team or not away_team:
                            continue

                        home_id = home_team.get('teamId')
                        away_id = away_team.get('teamId')
                        home_score = home_team.get('totalPoints', 0)
                        away_score = away_team.get('totalPoints', 0)

                        # Record home team performance
                        if home_id not in team_performances:
                            team_performances[home_id] = []
                        team_performances[home_id].append(WeeklyPerformance(
                            week=week,
                            points_for=home_score,
                            points_against=away_score,
                            won=home_score > away_score,
                            margin=home_score - away_score,
                            opponent_name=teams_info.get(away_id, {}).get('name', 'Unknown'),
                            is_playoff=week >= 15
                        ))

                        # Record away team performance
                        if away_id not in team_performances:
                            team_performances[away_id] = []
                        team_performances[away_id].append(WeeklyPerformance(
                            week=week,
                            points_for=away_score,
                            points_against=home_score,
                            won=away_score > home_score,
                            margin=away_score - home_score,
                            opponent_name=teams_info.get(home_id, {}).get('name', 'Unknown'),
                            is_playoff=week >= 15
                        ))
            except Exception as e:
                logger.warning(f"Failed to fetch data for week {week}: {e}")
                continue

        logger.info(f"Successfully collected data for {len(team_performances)} teams")
        return team_performances

    def collect_season_roster_data(self, weeks: int = 18) -> Dict[int, List[WeeklyRosterSnapshot]]:
        """
        Collect detailed roster data for all weeks of the season.
        Similar to collect_season_data() but preserves full roster details for optimization analysis.

        Args:
            weeks: Number of weeks to collect (default 18)

        Returns:
            Dict[team_id] -> List[WeeklyRosterSnapshot]
        """
        logger.info(f"Collecting roster data for {weeks} weeks...")

        # Cache teams_info once before loop
        teams_info = self.get_teams()
        roster_snapshots = {}

        for week in range(1, weeks + 1):
            logger.info(f"Fetching roster data for week {week}/{weeks}...")
            try:
                matchups = self.get_matchups(week)

                for matchup in matchups:
                    if matchup.get('matchupPeriodId') == week:
                        # Process both home and away teams
                        for team_type in ['home', 'away']:
                            team_data = matchup.get(team_type, {})
                            if not team_data:
                                continue

                            team_id = team_data.get('teamId')
                            if not team_id:
                                continue

                            team_name = teams_info.get(team_id, {}).get('name', f'Team {team_id}')
                            total_points = team_data.get('totalPoints', 0)

                            # Parse roster into starting and bench
                            roster_entries = team_data.get('rosterForCurrentScoringPeriod', {}).get('entries', [])
                            starting_roster, bench_roster = self.parse_roster(roster_entries, week)

                            # Calculate bench points
                            bench_points = sum(player.points for player in bench_roster)

                            # Calculate optimal lineup from all available players
                            all_players = starting_roster + bench_roster
                            optimal_points, optimal_lineup = self.calculate_optimal_lineup(all_players)

                            # Create snapshot
                            snapshot = WeeklyRosterSnapshot(
                                week=week,
                                team_id=team_id,
                                team_name=team_name,
                                starting_roster=starting_roster,
                                bench_roster=bench_roster,
                                total_points=total_points,
                                optimal_points=optimal_points,
                                bench_points=bench_points,
                                is_playoff=week >= 15
                            )

                            if team_id not in roster_snapshots:
                                roster_snapshots[team_id] = []
                            roster_snapshots[team_id].append(snapshot)

            except Exception as e:
                logger.warning(f"Failed to fetch roster data for week {week}: {e}")
                continue

        logger.info(f"Successfully collected roster data for {len(roster_snapshots)} teams")
        return roster_snapshots

    def calculate_optimal_lineup(self, all_players: List[PlayerPerformance]) -> tuple[float, List[PlayerPerformance]]:
        """
        Calculate the best possible lineup from available players using greedy algorithm.

        Standard ESPN lineup slots:
        - 1 QB
        - 2 RB
        - 2 WR
        - 1 TE
        - 1 FLEX (RB/WR/TE)
        - 1 K
        - 1 D/ST

        Args:
            all_players: Combined list of starting + bench players

        Returns:
            Tuple of (optimal_score, optimal_lineup)
        """
        # Filter out IR players and sort by points (highest first)
        available_players = [p for p in all_players if p.slot_position != 'IR']
        available_players.sort(key=lambda p: p.points, reverse=True)

        # Group players by position
        qbs = [p for p in available_players if p.position == 'QB']
        rbs = [p for p in available_players if p.position == 'RB']
        wrs = [p for p in available_players if p.position == 'WR']
        tes = [p for p in available_players if p.position == 'TE']
        ks = [p for p in available_players if p.position == 'K']
        dsts = [p for p in available_players if p.position == 'D/ST']

        optimal_lineup = []
        used_players = set()

        # Fill required positions with highest scorers
        # 1 QB
        if qbs:
            optimal_lineup.append(qbs[0])
            used_players.add(qbs[0].name)

        # 2 RBs
        for i in range(min(2, len(rbs))):
            optimal_lineup.append(rbs[i])
            used_players.add(rbs[i].name)

        # 2 WRs
        for i in range(min(2, len(wrs))):
            optimal_lineup.append(wrs[i])
            used_players.add(wrs[i].name)

        # 1 TE
        if tes:
            optimal_lineup.append(tes[0])
            used_players.add(tes[0].name)

        # 1 K
        if ks:
            optimal_lineup.append(ks[0])
            used_players.add(ks[0].name)

        # 1 D/ST
        if dsts:
            optimal_lineup.append(dsts[0])
            used_players.add(dsts[0].name)

        # FLEX slot - best unused RB/WR/TE
        flex_eligible = []
        for p in rbs[2:] if len(rbs) > 2 else []:
            if p.name not in used_players:
                flex_eligible.append(p)
        for p in wrs[2:] if len(wrs) > 2 else []:
            if p.name not in used_players:
                flex_eligible.append(p)
        for p in tes[1:] if len(tes) > 1 else []:
            if p.name not in used_players:
                flex_eligible.append(p)

        # Sort flex candidates by points and take best
        flex_eligible.sort(key=lambda p: p.points, reverse=True)
        if flex_eligible:
            optimal_lineup.append(flex_eligible[0])

        # Calculate total score
        optimal_score = sum(p.points for p in optimal_lineup)

        return optimal_score, optimal_lineup

    def calculate_roster_optimization_metrics(self, snapshot: WeeklyRosterSnapshot) -> RosterOptimizationMetrics:
        """Calculate how well a manager optimized their lineup for a given week."""

        # Calculate optimization percentage
        optimization_pct = (snapshot.total_points / snapshot.optimal_points * 100) if snapshot.optimal_points > 0 else 0

        # Points left on bench
        points_left_on_bench = snapshot.optimal_points - snapshot.total_points

        # Find worst starter (lowest scoring starter)
        worst_starter = min(snapshot.starting_roster, key=lambda p: p.points) if snapshot.starting_roster else None

        # Find best bench player (highest scoring bench player)
        best_bench_player = max(snapshot.bench_roster, key=lambda p: p.points) if snapshot.bench_roster else None

        return RosterOptimizationMetrics(
            week=snapshot.week,
            team_name=snapshot.team_name,
            actual_score=snapshot.total_points,
            optimal_score=snapshot.optimal_points,
            optimization_percentage=optimization_pct,
            points_left_on_bench=points_left_on_bench,
            worst_starter=worst_starter,
            best_bench_player=best_bench_player
        )

    def generate_season_optimization_report(self, roster_snapshots: Dict[int, List[WeeklyRosterSnapshot]]) -> str:
        """
        Generate roster optimization analysis for the season.

        Sections:
        1. Best Lineup Optimizer (highest avg optimization %)
        2. Most Points Left on Bench (season total)
        3. Biggest should-have-started decisions
        """
        if not roster_snapshots:
            return ""

        report = "📊 **ROSTER MANAGEMENT AWARDS** 📊\n\n"

        # Calculate metrics for all teams across all weeks
        team_metrics = {}  # team_id -> list of metrics
        for team_id, snapshots in roster_snapshots.items():
            team_metrics[team_id] = []
            for snapshot in snapshots:
                metrics = self.calculate_roster_optimization_metrics(snapshot)
                team_metrics[team_id].append(metrics)

        # 1. Best Lineup Optimizer (highest avg optimization %)
        team_avg_optimization = {}
        for team_id, metrics_list in team_metrics.items():
            if metrics_list:
                avg_opt = sum(m.optimization_percentage for m in metrics_list) / len(metrics_list)
                avg_actual = sum(m.actual_score for m in metrics_list) / len(metrics_list)
                avg_optimal = sum(m.optimal_score for m in metrics_list) / len(metrics_list)
                avg_wasted = sum(m.points_left_on_bench for m in metrics_list) / len(metrics_list)
                team_avg_optimization[team_id] = {
                    'team_name': metrics_list[0].team_name,
                    'avg_opt': avg_opt,
                    'avg_actual': avg_actual,
                    'avg_optimal': avg_optimal,
                    'avg_wasted': avg_wasted
                }

        if team_avg_optimization:
            best_optimizer = max(team_avg_optimization.items(), key=lambda x: x[1]['avg_opt'])
            best_team_data = best_optimizer[1]
            report += f"🎯 **Best Lineup Optimizer**: {best_team_data['team_name']}\n"
            report += f"   - Average Optimization: {best_team_data['avg_opt']:.1f}%\n"
            report += f"   - Averaged {best_team_data['avg_actual']:.1f} actual vs {best_team_data['avg_optimal']:.1f} optimal\n"
            report += f"   - Only {best_team_data['avg_wasted']:.1f} pts/week left on bench\n\n"

        # 2. Most Points Left on Bench (season total)
        team_total_wasted = {}
        for team_id, metrics_list in team_metrics.items():
            if metrics_list:
                total_wasted = sum(m.points_left_on_bench for m in metrics_list)
                total_actual = sum(m.actual_score for m in metrics_list)
                total_optimal = sum(m.optimal_score for m in metrics_list)
                team_total_wasted[team_id] = {
                    'team_name': metrics_list[0].team_name,
                    'total_wasted': total_wasted,
                    'total_actual': total_actual,
                    'total_optimal': total_optimal,
                    'ppg_diff': total_wasted / len(metrics_list) if metrics_list else 0
                }

        if team_total_wasted:
            worst_bench = max(team_total_wasted.items(), key=lambda x: x[1]['total_wasted'])
            worst_team_data = worst_bench[1]
            report += f"🪑 **Worst Bench Regret**: {worst_team_data['team_name']}\n"
            report += f"   - Total: {worst_team_data['total_wasted']:.1f} pts left on bench all season\n"
            report += f"   - With optimal lineups: {worst_team_data['total_actual']:.1f} → {worst_team_data['total_optimal']:.1f} pts\n"
            report += f"   - Could have scored {worst_team_data['ppg_diff']:.1f} more PPG\n\n"

        # 3. Biggest should-have-started decisions (single week blunders)
        all_bad_decisions = []
        for team_id, metrics_list in team_metrics.items():
            for metrics in metrics_list:
                if metrics.worst_starter and metrics.best_bench_player:
                    diff = metrics.best_bench_player.points - metrics.worst_starter.points
                    if diff > 0:  # Bench player scored more
                        all_bad_decisions.append({
                            'team_name': metrics.team_name,
                            'week': metrics.week,
                            'started': metrics.worst_starter,
                            'benched': metrics.best_bench_player,
                            'diff': diff
                        })

        if all_bad_decisions:
            all_bad_decisions.sort(key=lambda x: x['diff'], reverse=True)
            worst_decision = all_bad_decisions[0]
            report += f"💀 **Biggest Lineup Blunder**:\n"
            report += f"   - {worst_decision['team_name']} (Week {worst_decision['week']})\n"
            report += f"   - Started: {worst_decision['started'].name} ({worst_decision['started'].points:.1f} pts)\n"
            report += f"   - Benched: {worst_decision['benched'].name} ({worst_decision['benched'].points:.1f} pts)\n"
            report += f"   - Cost: {worst_decision['diff']:.1f} pts\n\n"

        return report

    def test_transaction_views(self, week: int = 1) -> Dict[str, Any]:
        """
        Test ESPN API views to discover transaction data availability.

        Tests these views:
        - mActivity (90% confidence)
        - mTransactions (85% confidence)
        - mMatchupScore (for recent activity)

        Args:
            week: Week number to test (default 1)

        Returns:
            Dict with availability status for each view
        """
        logger.info(f"Testing ESPN API for transaction data availability...")

        results = {}
        views_to_test = ['mActivity', 'mTransactions', 'mMatchupScore']

        for view in views_to_test:
            try:
                time.sleep(0.5)  # Rate limiting
                params = {'view': view}
                if view != 'mActivity':  # Some views need a scoring period
                    params['scoringPeriodId'] = week

                response = requests.get(self.base_url, params=params, headers=self.headers, cookies=self.cookies)

                logger.info(f"\n{'='*60}")
                logger.info(f"Testing view: {view}")
                logger.info(f"  URL: {response.url}")
                logger.info(f"  Status: {response.status_code}")

                if response.status_code == 200:
                    data = response.json()
                    content_size = len(response.content)

                    # Check for transaction-related keys
                    transaction_keys = ['transactions', 'activity', 'acquisitions', 'drops', 'trades']
                    found_keys = [key for key in transaction_keys if key in data]

                    results[view] = {
                        'available': True,
                        'status_code': response.status_code,
                        'content_size': content_size,
                        'transaction_keys': found_keys,
                        'sample_keys': list(data.keys())[:10]
                    }

                    logger.info(f"  ✓ Available ({content_size:,} bytes)")
                    logger.info(f"  Transaction keys found: {found_keys}")
                    logger.info(f"  Sample top-level keys: {results[view]['sample_keys']}")

                else:
                    results[view] = {
                        'available': False,
                        'status_code': response.status_code,
                        'error': f"HTTP {response.status_code}"
                    }
                    logger.info(f"  ✗ Not Available (HTTP {response.status_code})")

            except Exception as e:
                results[view] = {
                    'available': False,
                    'error': str(e)
                }
                logger.warning(f"  ✗ Error testing {view}: {e}")

        logger.info(f"\n{'='*60}")
        logger.info("Transaction API Test Summary:")
        for view, result in results.items():
            status = "✓ Available" if result.get('available') else "✗ Not Available"
            logger.info(f"  {view}: {status}")

        return results

    def test_alternative_transaction_endpoints(self) -> Dict[str, Any]:
        """
        Comprehensive test of alternative ESPN API endpoints for transaction data.

        Tests:
        1. Team-specific transaction endpoints
        2. Communications/activity feeds
        3. Player-centric views
        4. Different parameter combinations

        Returns:
            Dict with detailed results for each tested endpoint
        """
        logger.info(f"\n{'='*60}")
        logger.info("COMPREHENSIVE TRANSACTION ENDPOINT SEARCH")
        logger.info(f"{'='*60}")

        results = {}

        # Get first team ID for team-specific tests
        teams = self.get_teams()
        first_team_id = list(teams.keys())[0] if teams else None

        # Test configurations
        test_configs = [
            # Communications/Activity
            ('kona_league_communication', {'view': 'kona_league_communication'}),
            ('mLiveScoring', {'view': 'mLiveScoring'}),
            ('kona_league_latest_activity', {'view': 'kona_league_latest_activity'}),

            # Player-centric
            ('kona_playercard', {'view': 'kona_playercard'}),
            ('mPositionalRatings', {'view': 'mPositionalRatings'}),

            # Draft and acquisition
            ('mDraftDetail', {'view': 'mDraftDetail'}),
            ('mTeam', {'view': 'mTeam'}),

            # Try modular with different filters
            ('modular_transactions', {
                'view': 'modular',
                'filter': '{"transactions":{"filterType":{"value":["WAIVER","FREEAGENT","TRADE"]}}}',
            }),

            # Try kona prefix variations
            ('kona_transactions', {'view': 'kona_transactions'}),
            ('kona_waiver_report', {'view': 'kona_waiver_report'}),
        ]

        # Test team-specific endpoint if we have a team ID
        if first_team_id:
            team_url = f"{self.base_url.replace('/leagueId/', f'/leagueId/{self.league_id}/teams/{first_team_id}')}"
            test_configs.append(('team_transactions', {}, team_url))

        for test_name, params, *custom_url in test_configs:
            try:
                time.sleep(0.5)  # Rate limiting

                url = custom_url[0] if custom_url else self.base_url

                logger.info(f"\n{'-'*60}")
                logger.info(f"Testing: {test_name}")
                logger.info(f"  URL: {url}")
                logger.info(f"  Params: {params}")

                response = requests.get(url, params=params, headers=self.headers, cookies=self.cookies)

                logger.info(f"  Status: {response.status_code}")

                if response.status_code == 200:
                    data = response.json()
                    content_size = len(response.content)

                    # Deep search for transaction-related data
                    transaction_indicators = self._deep_search_transactions(data)

                    results[test_name] = {
                        'available': True,
                        'status_code': response.status_code,
                        'content_size': content_size,
                        'transaction_indicators': transaction_indicators,
                        'top_level_keys': list(data.keys())[:15],
                    }

                    logger.info(f"  ✓ Available ({content_size:,} bytes)")
                    logger.info(f"  Top-level keys: {results[test_name]['top_level_keys']}")

                    if transaction_indicators['found']:
                        logger.info(f"  🎯 TRANSACTION DATA FOUND!")
                        logger.info(f"     Locations: {transaction_indicators['locations']}")
                        logger.info(f"     Sample: {transaction_indicators['sample'][:200] if transaction_indicators['sample'] else 'N/A'}")
                    else:
                        logger.info(f"  ℹ️  No transaction data found")

                else:
                    results[test_name] = {
                        'available': False,
                        'status_code': response.status_code,
                    }
                    logger.info(f"  ✗ Not Available (HTTP {response.status_code})")

            except Exception as e:
                results[test_name] = {
                    'available': False,
                    'error': str(e)
                }
                logger.warning(f"  ✗ Error: {e}")

        # Summary
        logger.info(f"\n{'='*60}")
        logger.info("SEARCH SUMMARY")
        logger.info(f"{'='*60}")

        found_any = False
        for test_name, result in results.items():
            if result.get('transaction_indicators', {}).get('found'):
                logger.info(f"✓ {test_name}: TRANSACTION DATA FOUND")
                found_any = True
            elif result.get('available'):
                logger.info(f"○ {test_name}: Available but no transaction data")
            else:
                logger.info(f"✗ {test_name}: Not available")

        if not found_any:
            logger.info(f"\n⚠️  No transaction data found in any tested endpoint")
            logger.info(f"   Transaction features may not be available via ESPN API")

        return results

    def _deep_search_transactions(self, data: Any, path: str = "root", max_depth: int = 5) -> Dict[str, Any]:
        """
        Recursively search for transaction-related data in API response.

        Args:
            data: Data to search (dict, list, or primitive)
            path: Current path in data structure
            max_depth: Maximum recursion depth

        Returns:
            Dict with 'found' boolean, 'locations' list, and 'sample' data
        """
        if max_depth <= 0:
            return {'found': False, 'locations': [], 'sample': None}

        # Keywords that indicate transaction data
        transaction_keywords = [
            'transaction', 'waiver', 'acquisition', 'drop', 'trade',
            'added', 'released', 'pickup', 'claim', 'bid'
        ]

        result = {'found': False, 'locations': [], 'sample': None}

        if isinstance(data, dict):
            # Check keys
            for key in data.keys():
                key_lower = str(key).lower()
                if any(keyword in key_lower for keyword in transaction_keywords):
                    # Found a promising key
                    value = data[key]
                    if value:  # Only count non-empty values
                        result['found'] = True
                        result['locations'].append(f"{path}.{key}")
                        if not result['sample']:
                            result['sample'] = str(value)[:500]

            # Recurse into values
            for key, value in data.items():
                sub_result = self._deep_search_transactions(value, f"{path}.{key}", max_depth - 1)
                if sub_result['found']:
                    result['found'] = True
                    result['locations'].extend(sub_result['locations'])
                    if not result['sample']:
                        result['sample'] = sub_result['sample']

        elif isinstance(data, list):
            for i, item in enumerate(data[:10]):  # Check first 10 items
                sub_result = self._deep_search_transactions(item, f"{path}[{i}]", max_depth - 1)
                if sub_result['found']:
                    result['found'] = True
                    result['locations'].extend(sub_result['locations'])
                    if not result['sample']:
                        result['sample'] = sub_result['sample']

        return result

    def inspect_transaction_data_structure(self) -> Dict[str, Any]:
        """
        Inspect the structure of transaction data in kona_playercard view.

        Returns:
            Dict with sample transaction data and structure analysis
        """
        logger.info("\n" + "="*60)
        logger.info("INSPECTING TRANSACTION DATA STRUCTURE")
        logger.info("="*60)

        try:
            # Fetch kona_playercard data
            time.sleep(0.5)
            params = {'view': 'kona_playercard'}
            response = requests.get(self.base_url, params=params, headers=self.headers, cookies=self.cookies)

            if response.status_code != 200:
                logger.error(f"Failed to fetch kona_playercard: HTTP {response.status_code}")
                return {'error': f'HTTP {response.status_code}'}

            data = response.json()
            players = data.get('players', [])

            logger.info(f"Found {len(players)} players in response")

            # Find players with transaction data
            players_with_transactions = []
            for i, player_data in enumerate(players[:50]):  # Check first 50 players
                transactions = player_data.get('transactions', [])
                if transactions:
                    players_with_transactions.append({
                        'index': i,
                        'onTeamId': player_data.get('onTeamId'),
                        'player_name': player_data.get('player', {}).get('fullName', 'Unknown'),
                        'transaction_count': len(transactions),
                        'transactions': transactions
                    })

            logger.info(f"\nFound {len(players_with_transactions)} players with transaction history")

            if players_with_transactions:
                # Show details for first player with transactions
                sample = players_with_transactions[0]
                logger.info(f"\nSample Player: {sample['player_name']}")
                logger.info(f"  Team ID: {sample['onTeamId']}")
                logger.info(f"  Transaction Count: {sample['transaction_count']}")
                logger.info(f"\nSample Transaction Structure:")

                for i, trans in enumerate(sample['transactions'][:3]):  # Show first 3 transactions
                    logger.info(f"\n  Transaction {i+1}:")
                    logger.info(f"    Keys: {list(trans.keys())}")
                    for key, value in trans.items():
                        logger.info(f"      {key}: {value}")

            # Also check mTeam view for transaction counters
            logger.info("\n" + "-"*60)
            logger.info("Checking mTeam for transaction counters...")

            time.sleep(0.5)
            params = {'view': 'mTeam'}
            response = requests.get(self.base_url, params=params, headers=self.headers, cookies=self.cookies)

            if response.status_code == 200:
                data = response.json()
                teams = data.get('teams', [])

                logger.info(f"\nFound {len(teams)} teams")

                if teams:
                    sample_team = teams[0]
                    logger.info(f"\nSample Team Transaction Counter:")
                    trans_counter = sample_team.get('transactionCounter', {})
                    for key, value in trans_counter.items():
                        logger.info(f"  {key}: {value}")

            return {
                'players_with_transactions': len(players_with_transactions),
                'sample_transactions': players_with_transactions[:3] if players_with_transactions else [],
                'total_players': len(players)
            }

        except Exception as e:
            logger.error(f"Error inspecting transaction data: {e}")
            return {'error': str(e)}

    def calculate_season_stats(self, team_performances: Dict[int, List[WeeklyPerformance]],
                              teams_info: Dict[int, Dict[str, Any]]) -> List[SeasonTeamStats]:
        """
        Calculate comprehensive season statistics from weekly performance data.

        Args:
            team_performances: Weekly performance data per team
            teams_info: Team metadata from get_teams()

        Returns:
            List of SeasonTeamStats objects sorted by final standing
        """
        season_stats = []

        for team_id, performances in team_performances.items():
            team_data = teams_info.get(team_id, {})

            # Sort performances by week
            performances.sort(key=lambda p: p.week)

            # Calculate basic stats
            wins = sum(1 for p in performances if p.won)
            losses = sum(1 for p in performances if not p.won)
            total_pf = sum(p.points_for for p in performances)
            total_pa = sum(p.points_against for p in performances)

            weekly_scores = [p.points_for for p in performances]
            avg_pf = total_pf / len(performances) if performances else 0
            avg_pa = total_pa / len(performances) if performances else 0

            # Find peak and trough weeks
            max_score_week = max(performances, key=lambda p: p.points_for) if performances else None
            min_score_week = min(performances, key=lambda p: p.points_for) if performances else None

            # Calculate consistency (standard deviation)
            std_dev = statistics.stdev(weekly_scores) if len(weekly_scores) > 1 else 0

            # Calculate streaks
            current_streak = 0
            longest_win = 0
            longest_loss = 0
            temp_win_streak = 0
            temp_loss_streak = 0

            for perf in performances:
                if perf.won:
                    temp_win_streak += 1
                    temp_loss_streak = 0
                    longest_win = max(longest_win, temp_win_streak)
                else:
                    temp_loss_streak += 1
                    temp_win_streak = 0
                    longest_loss = max(longest_loss, temp_loss_streak)

            # Current streak is the last streak
            if performances:
                current_streak = temp_win_streak if performances[-1].won else -temp_loss_streak

            # Calculate playoff-specific stats
            regular_season_perfs = [p for p in performances if not p.is_playoff]
            playoff_perfs = [p for p in performances if p.is_playoff]

            reg_wins = sum(1 for p in regular_season_perfs if p.won)
            reg_losses = sum(1 for p in regular_season_perfs if not p.won)
            regular_season_record = f"{reg_wins}-{reg_losses}" if regular_season_perfs else "0-0"

            playoff_wins = sum(1 for p in playoff_perfs if p.won)
            playoff_losses = sum(1 for p in playoff_perfs if not p.won)
            playoff_record = f"{playoff_wins}-{playoff_losses}" if playoff_perfs else "0-0"

            made_playoffs = len(playoff_perfs) > 0
            # Playoff finish: 1=champion (3-0), 2=runner-up (2-1), etc.
            # For now, set to 0 (will be determined by final standings/record)
            playoff_finish = 0

            # Get team name and owner name
            team_name = team_data.get('name', '')
            owner_name = team_data.get('owner', 'Unknown')

            # Only log warning if both are missing
            if not team_name or team_name == 'Unknown':
                logger.warning(f"Team {team_id} has no name or owner information available.")
                team_name = f"Team {team_id}"

            season_stats.append(SeasonTeamStats(
                team_name=team_name,
                owner_name=owner_name,
                wins=wins,
                losses=losses,
                ties=0,
                record=team_data.get('record', f'{wins}-{losses}'),
                total_points_for=total_pf,
                total_points_against=total_pa,
                average_points_for=avg_pf,
                average_points_against=avg_pa,
                weekly_performances=performances,
                highest_score=max_score_week.points_for if max_score_week else 0,
                highest_score_week=max_score_week.week if max_score_week else 0,
                lowest_score=min_score_week.points_for if min_score_week else 0,
                lowest_score_week=min_score_week.week if min_score_week else 0,
                points_std_dev=std_dev,
                consistency_rank=0,  # Will be set after sorting all teams
                current_streak=current_streak,
                longest_win_streak=longest_win,
                longest_loss_streak=longest_loss,
                final_standing=team_data.get('standing', 0),
                regular_season_record=regular_season_record,
                playoff_record=playoff_record,
                made_playoffs=made_playoffs,
                playoff_finish=playoff_finish
            ))

        # Rank teams by consistency (lower std_dev = more consistent)
        season_stats.sort(key=lambda s: s.points_std_dev)
        for i, stats in enumerate(season_stats, 1):
            stats.consistency_rank = i

        # Re-sort by standings
        season_stats.sort(key=lambda s: s.final_standing if s.final_standing > 0 else 999)

        return season_stats

    def generate_scoring_trend_chart(self, performances: List[WeeklyPerformance],
                                    team_name: str, width: int = 60) -> str:
        """
        Generate ASCII line chart showing week-by-week scoring trend.

        Args:
            performances: Weekly performance data
            team_name: Team name for chart title
            width: Character width of chart

        Returns:
            ASCII art chart string
        """
        if not performances:
            return ""

        scores = [p.points_for for p in performances]
        weeks = [p.week for p in performances]

        max_score = max(scores)
        min_score = min(scores)
        score_range = max_score - min_score if max_score > min_score else 1

        chart = f"\n{team_name} - Weekly Scoring Trend\n"
        chart += "─" * width + "\n"

        # Create 10 rows for the chart (top to bottom)
        height = 10
        for row in range(height, -1, -1):
            threshold = min_score + (score_range * row / height)
            line = f"{threshold:6.1f} │"

            for i, score in enumerate(scores):
                if abs(score - threshold) < (score_range / height / 2):
                    line += " ●"
                elif score > threshold:
                    line += " │"
                else:
                    line += "  "

            chart += line + "\n"

        # X-axis
        chart += "       └" + "─" * (len(weeks) * 2) + "\n"
        chart += "         " + "".join(f"{w:2d}" for w in weeks) + "\n"
        chart += "         Week Number\n"

        return chart

    def generate_comparison_table(self, season_stats: List[SeasonTeamStats]) -> str:
        """
        Generate ASCII table comparing all teams' season stats.

        Args:
            season_stats: List of SeasonTeamStats objects

        Returns:
            Formatted ASCII table string
        """
        table = "\n"
        table += "┌─────┬──────────────────────────┬────────┬────────┬────────┬────────┬──────────┐\n"
        table += "│ Rk  │ Team                     │ Record │ Avg PF │ Avg PA │ StdDev │ Streak   │\n"
        table += "├─────┼──────────────────────────┼────────┼────────┼────────┼────────┼──────────┤\n"

        for i, stats in enumerate(season_stats, 1):
            streak_str = f"W{stats.current_streak}" if stats.current_streak > 0 else f"L{abs(stats.current_streak)}"
            if stats.current_streak == 0:
                streak_str = "---"

            # Truncate team name if too long
            team_display = stats.team_name[:24] if len(stats.team_name) <= 24 else stats.team_name[:21] + "..."

            table += f"│ {i:2d}  │ {team_display:24s} │ {stats.record:6s} │ {stats.average_points_for:6.1f} │ {stats.average_points_against:6.1f} │ {stats.points_std_dev:6.1f} │ {streak_str:8s} │\n"

        table += "└─────┴──────────────────────────┴────────┴────────┴────────┴────────┴──────────┘\n"

        return table

    def generate_recap(self, week: int) -> str:
        """Generate a comprehensive weekly recap with all requested details."""
        try:
            # Fetch all data
            matchups = self.get_matchups(week)
            teams_info = self.get_teams()
            league_info = self.get_league_info()
            league_name = league_info.get('settings', {}).get('name', 'Fantasy League')
            standings = self.get_league_standings()
            headlines = self.get_nfl_headlines(week)
            
            recap = f"""
🏈 **{league_name} - Week {week} Comprehensive Recap** 🏈
{'=' * 60}

"""
            
            # Track stats for analysis
            high_score = 0
            low_score = float('inf')
            closest_game = float('inf')
            blowout_margin = 0
            matchup_results = []
            all_performances = []
            
            # Process matchups with detailed roster information
            for matchup in matchups:
                if matchup.get('matchupPeriodId') == week:
                    home_team = matchup.get('home', {})
                    away_team = matchup.get('away', {})
                    
                    if not home_team or not away_team:
                        continue
                    
                    home_score = home_team.get('totalPoints', 0)
                    away_score = away_team.get('totalPoints', 0)
                    home_info = teams_info.get(home_team.get('teamId'), {})
                    away_info = teams_info.get(away_team.get('teamId'), {})
                    
                    # Parse rosters - use the correct roster key
                    home_roster_data = home_team.get('rosterForMatchupPeriod', {}).get('entries', [])
                    away_roster_data = away_team.get('rosterForMatchupPeriod', {}).get('entries', [])
                    
                    home_starters, home_bench = self.parse_roster(home_roster_data, week)
                    away_starters, away_bench = self.parse_roster(away_roster_data, week)
                    
                    # Create TeamStats objects
                    home_team_stats = TeamStats(
                        team_name=home_info.get('name', 'Home Team'),
                        owner_name=home_info.get('owner', 'Unknown'),
                        points_for=home_score,
                        points_against=away_score,
                        record=home_info.get('record', '0-0'),
                        starting_roster=home_starters,
                        bench_roster=home_bench,
                        standings_position=home_info.get('standing', 0)
                    )
                    
                    away_team_stats = TeamStats(
                        team_name=away_info.get('name', 'Away Team'),
                        owner_name=away_info.get('owner', 'Unknown'),
                        points_for=away_score,
                        points_against=home_score,
                        record=away_info.get('record', '0-0'),
                        starting_roster=away_starters,
                        bench_roster=away_bench,
                        standings_position=away_info.get('standing', 0)
                    )
                    
                    margin = abs(home_score - away_score)
                    winner = home_team_stats if home_score > away_score else away_team_stats
                    loser = away_team_stats if home_score > away_score else home_team_stats
                    
                    matchup_result = MatchupResult(
                        home_team=home_team_stats,
                        away_team=away_team_stats,
                        home_score=home_score,
                        away_score=away_score,
                        margin=margin,
                        winner=winner,
                        loser=loser
                    )
                    matchup_results.append(matchup_result)
                    
                    # Track all player performances
                    all_performances.extend(home_starters + away_starters)
                    
                    # Track stats
                    high_score = max(high_score, home_score, away_score)
                    low_score = min(low_score, home_score, away_score)
                    closest_game = min(closest_game, margin)
                    blowout_margin = max(blowout_margin, margin)
            
            # Add NFL Headlines
            recap += "📰 **NFL HEADLINES THAT SHAPED THE WEEK** 📰\n"
            for headline in headlines:
                recap += f"{headline}\n"
            recap += "\n"
            
            # Add League Standings
            recap += "🏆 **CURRENT LEAGUE STANDINGS** 🏆\n"
            for i, team in enumerate(standings[:8], 1):  # Top 8 teams
                recap += f"{i:2d}. {team['team_name']} ({team['owner']}) - {team['record']} - {team['points_for']:.1f} PF\n"
            recap += "\n"
            
            # Week highlights
            recap += "📊 **WEEK {week} HIGHLIGHTS** 📊\n".format(week=week)
            recap += f"🎯 Highest Score: {high_score:.1f} points\n"
            recap += f"😅 Lowest Score: {low_score:.1f} points\n"
            recap += f"⚡ Closest Margin: {closest_game:.1f} points\n"
            recap += f"💥 Biggest Blowout: {blowout_margin:.1f} points\n\n"
            
            # Detailed matchup results
            recap += "🥊 **DETAILED MATCHUP BREAKDOWN** 🥊\n"
            for result in matchup_results:
                excitement = ""
                if result.margin < 5:
                    excitement = " 🔥 THRILLER!"
                elif result.margin > 30:
                    excitement = " 💀 BLOWOUT!"
                
                recap += f"\n**{result.winner.team_name} defeats {result.loser.team_name}**\n"
                recap += f"Final Score: {result.winner.points_for:.1f} - {result.loser.points_for:.1f}{excitement}\n"
                recap += f"Managers: {result.winner.owner_name} vs {result.loser.owner_name}\n"
                recap += f"Records: {result.winner.record} vs {result.loser.record}\n\n"
                
                # Show starting lineups
                recap += f"**{result.winner.team_name} Starting Lineup (Winner):**\n"
                for player in sorted(result.winner.starting_roster, key=lambda x: x.points, reverse=True):
                    recap += f"  {player.slot_position}: {player.name} ({player.team}) - {player.points:.1f} pts\n"
                
                recap += f"\n**{result.loser.team_name} Starting Lineup:**\n"
                for player in sorted(result.loser.starting_roster, key=lambda x: x.points, reverse=True):
                    recap += f"  {player.slot_position}: {player.name} ({player.team}) - {player.points:.1f} pts\n"
                
                # Show top bench performers if they scored well
                winner_bench_top = [p for p in result.winner.bench_roster if p.points > 10]
                loser_bench_top = [p for p in result.loser.bench_roster if p.points > 10]
                
                if winner_bench_top:
                    recap += f"\n**{result.winner.team_name} Notable Bench:**\n"
                    for player in sorted(winner_bench_top, key=lambda x: x.points, reverse=True)[:3]:
                        recap += f"  {player.name} ({player.team}) - {player.points:.1f} pts\n"
                
                if loser_bench_top:
                    recap += f"\n**{result.loser.team_name} Notable Bench:**\n"
                    for player in sorted(loser_bench_top, key=lambda x: x.points, reverse=True)[:3]:
                        recap += f"  {player.name} ({player.team}) - {player.points:.1f} pts\n"
                
                recap += "\n" + "─" * 50 + "\n"
            
            # Player performance analysis
            recap += self._generate_performance_analysis(all_performances)
            
            # Commentary
            recap += self._generate_enhanced_commentary(matchup_results, high_score, low_score, closest_game, blowout_margin)
            
            return recap
            
        except Exception as e:
            return f"Failed to generate comprehensive recap: {str(e)}"

    def _generate_playoff_results_section(self, season_stats: List[SeasonTeamStats]) -> str:
        """Generate playoff results section for season recap."""
        playoff_section = ""

        # Find teams that made playoffs
        playoff_teams = [s for s in season_stats if s.made_playoffs]

        if not playoff_teams:
            return ""  # No playoff data available

        playoff_section += "🏆 **PLAYOFF RESULTS** 🏆\n"

        # Find regular season champion (best regular season record)
        reg_season_champ = max(season_stats, key=lambda s: (
            int(s.regular_season_record.split('-')[0]) if s.regular_season_record else 0
        ))

        # Find playoff champion (best overall finish or most playoff wins)
        playoff_champ = max(playoff_teams, key=lambda s: (
            int(s.playoff_record.split('-')[0]) if s.playoff_record else 0,
            s.total_points_for
        ))

        # Show playoff champions
        playoff_section += f"Regular Season Champion: {reg_season_champ.team_name} ({reg_season_champ.regular_season_record})\n"

        if playoff_champ.playoff_record and playoff_champ.playoff_record != "0-0":
            playoff_section += f"Playoff Champion: {playoff_champ.team_name} ({playoff_champ.playoff_record} in playoffs)\n"

        # Show all playoff teams and their records
        playoff_section += f"\nPlayoff Teams ({len(playoff_teams)}):\n"
        for stats in sorted(playoff_teams, key=lambda s: int(s.playoff_record.split('-')[0]) if s.playoff_record else 0, reverse=True):
            playoff_section += f"  • {stats.team_name}: {stats.playoff_record} playoff record\n"

        playoff_section += "\n"
        return playoff_section

    def generate_season_recap(self, weeks: int = 18) -> tuple:
        """
        Generate comprehensive season recap with analysis and trends.

        Args:
            weeks: Number of weeks in regular season (default 17)

        Returns:
            Tuple of (simple_recap, enhanced_recap) strings
        """
        try:
            logger.info(f"Generating season recap for {weeks} weeks...")

            # Validate season completion
            current_week = self.get_current_week()
            if current_week < weeks:
                warning_msg = f"⚠️ Season not complete. Currently at week {current_week}/{weeks}.\n"
                return (warning_msg, warning_msg)

            # Collect all data
            teams_info = self.get_teams()
            league_info = self.get_league_info()
            league_name = league_info.get('settings', {}).get('name', 'Fantasy League')

            team_performances = self.collect_season_data(weeks)
            season_stats = self.calculate_season_stats(team_performances, teams_info)

            # Collect roster data for optimization analysis
            logger.info("Collecting roster data for optimization analysis...")
            roster_snapshots = self.collect_season_roster_data(weeks)
            optimization_report = self.generate_season_optimization_report(roster_snapshots)

            # Generate both formats
            simple_recap = self._generate_simple_season_recap(
                league_name, weeks, season_stats, optimization_report
            )

            enhanced_recap = self._generate_enhanced_season_recap(
                league_name, weeks, season_stats, optimization_report
            )

            return simple_recap, enhanced_recap

        except Exception as e:
            error_msg = f"Failed to generate season recap: {str(e)}"
            logger.error(error_msg)
            return error_msg, error_msg

    def _generate_simple_season_recap(self, league_name: str, weeks: int,
                                      season_stats: List[SeasonTeamStats],
                                      optimization_report: str = "") -> str:
        """Generate simple text format season recap."""

        recap = f"""
🏈 **{league_name} - {self.season} Season Recap (Weeks 1-{weeks})** 🏈
{'=' * 60}

"""

        # SECTION 1: FINAL STANDINGS
        recap += "🏆 **FINAL SEASON STANDINGS** 🏆\n"
        for i, stats in enumerate(season_stats, 1):
            recap += f"{i:2d}. {stats.team_name} ({stats.owner_name}) - {stats.record} - {stats.total_points_for:.1f} PF\n"
        recap += "\n"

        # SECTION 2: PLAYOFF RESULTS
        playoff_section = self._generate_playoff_results_section(season_stats)
        if playoff_section:
            recap += playoff_section

        # SECTION 3: ROSTER MANAGEMENT
        if optimization_report:
            recap += optimization_report

        # SECTION 4: SEASON HIGHLIGHTS
        all_weekly_highs = []
        all_weekly_lows = []
        for stats in season_stats:
            all_weekly_highs.append((stats.team_name, stats.highest_score, stats.highest_score_week))
            all_weekly_lows.append((stats.team_name, stats.lowest_score, stats.lowest_score_week))

        season_high = max(all_weekly_highs, key=lambda x: x[1])
        season_low = min(all_weekly_lows, key=lambda x: x[1])
        most_consistent = min(season_stats, key=lambda s: s.points_std_dev)
        most_volatile = max(season_stats, key=lambda s: s.points_std_dev)

        recap += "📊 **SEASON HIGHLIGHTS** 📊\n"
        recap += f"🎯 Season High Score: {season_high[1]:.1f} pts ({season_high[0]}, Week {season_high[2]})\n"
        recap += f"😅 Season Low Score: {season_low[1]:.1f} pts ({season_low[0]}, Week {season_low[2]})\n"
        recap += f"📈 Most Consistent: {most_consistent.team_name} (StdDev: {most_consistent.points_std_dev:.1f})\n"
        recap += f"📉 Most Volatile: {most_volatile.team_name} (StdDev: {most_volatile.points_std_dev:.1f})\n\n"

        # SECTION 5: TEAM-BY-TEAM BREAKDOWN
        recap += "👥 **TEAM-BY-TEAM SEASON ANALYSIS** 👥\n\n"

        for stats in season_stats:
            recap += f"**{stats.team_name}** ({stats.owner_name})\n"
            recap += f"  Final Record: {stats.record} - Rank #{stats.final_standing}\n"

            # Show regular season vs playoff split if available
            if stats.made_playoffs:
                recap += f"  Regular Season: {stats.regular_season_record} | Playoffs: {stats.playoff_record}\n"
            elif stats.regular_season_record and stats.regular_season_record != "0-0":
                recap += f"  Regular Season: {stats.regular_season_record}\n"

            recap += f"  Total Points: {stats.total_points_for:.1f} PF, {stats.total_points_against:.1f} PA\n"
            recap += f"  Average: {stats.average_points_for:.1f} PPG\n"
            recap += f"  Best Week: {stats.highest_score:.1f} pts (Week {stats.highest_score_week})\n"
            recap += f"  Worst Week: {stats.lowest_score:.1f} pts (Week {stats.lowest_score_week})\n"
            recap += f"  Consistency: {stats.points_std_dev:.1f} StdDev (Rank #{stats.consistency_rank})\n"

            # Streak info
            if stats.longest_win_streak > 0:
                recap += f"  🔥 Longest Win Streak: {stats.longest_win_streak} games\n"
            if stats.longest_loss_streak > 0:
                recap += f"  💀 Longest Loss Streak: {stats.longest_loss_streak} games\n"

            streak_emoji = "📈" if stats.current_streak > 0 else "📉"
            streak_type = "win" if stats.current_streak > 0 else "loss"
            if stats.current_streak != 0:
                recap += f"  {streak_emoji} Finished on {abs(stats.current_streak)}-game {streak_type} streak\n"

            recap += "\n"

        # SECTION 6: LEAGUE-WIDE INSIGHTS
        recap += self._generate_season_commentary(season_stats, weeks)

        return recap

    def _generate_enhanced_season_recap(self, league_name: str, weeks: int,
                                       season_stats: List[SeasonTeamStats],
                                       optimization_report: str = "") -> str:
        """Generate enhanced format with ASCII tables and charts."""

        recap = f"""
╔════════════════════════════════════════════════════════════╗
║  {league_name} - {self.season} Season Detailed Analysis
║  Regular Season: Weeks 1-{weeks}
╚════════════════════════════════════════════════════════════╝

"""

        # SECTION 1: COMPARISON TABLE
        recap += "📊 SEASON STATISTICS COMPARISON\n"
        recap += self.generate_comparison_table(season_stats)
        recap += "\n"

        # SECTION 2: SCORING TRENDS FOR EACH TEAM
        recap += "\n📈 WEEKLY SCORING TRENDS\n"
        recap += "=" * 60 + "\n"

        for stats in season_stats:
            recap += self.generate_scoring_trend_chart(stats.weekly_performances, stats.team_name)
            recap += "\n"

        # SECTION 3: HEAD-TO-HEAD MATRIX
        recap += "\n🥊 HEAD-TO-HEAD RESULTS MATRIX\n"
        recap += self._generate_h2h_matrix(season_stats)
        recap += "\n"

        # SECTION 4: ROSTER OPTIMIZATION ANALYSIS
        if optimization_report:
            recap += "\n" + "=" * 60 + "\n"
            recap += optimization_report

        # SECTION 5: AWARDS AND SUPERLATIVES
        recap += "\n🏅 SEASON AWARDS\n"
        recap += "=" * 60 + "\n"
        recap += self._generate_season_awards(season_stats)

        # SECTION 6: Include simple recap commentary
        recap += "\n" + "=" * 60 + "\n"
        recap += self._generate_season_commentary(season_stats, weeks)

        return recap

    def _generate_h2h_matrix(self, season_stats: List[SeasonTeamStats]) -> str:
        """Generate head-to-head matchup results matrix."""

        # Build matchup records
        h2h_records = {}
        for stats in season_stats:
            h2h_records[stats.team_name] = {}
            for perf in stats.weekly_performances:
                opp = perf.opponent_name
                if opp not in h2h_records[stats.team_name]:
                    h2h_records[stats.team_name][opp] = {'wins': 0, 'losses': 0}

                if perf.won:
                    h2h_records[stats.team_name][opp]['wins'] += 1
                else:
                    h2h_records[stats.team_name][opp]['losses'] += 1

        # Create matrix display
        matrix = "\nNote: Shows wins-losses for each matchup\n\n"

        team_names = [s.team_name for s in season_stats]
        for team in team_names:
            matrix += f"{team[:20]:20s}: "
            for opponent in team_names:
                if team == opponent:
                    matrix += "  --  "
                else:
                    record = h2h_records.get(team, {}).get(opponent, {'wins': 0, 'losses': 0})
                    matrix += f" {record['wins']}-{record['losses']} "
            matrix += "\n"

        return matrix

    def _generate_season_awards(self, season_stats: List[SeasonTeamStats]) -> str:
        """Generate fun season awards and superlatives."""

        awards = ""

        # Champion
        champion = season_stats[0]
        awards += f"🏆 **Champion**: {champion.team_name} ({champion.owner_name})\n"
        awards += f"   {champion.record} record, {champion.total_points_for:.1f} total points\n\n"

        # Highest scoring
        highest_scorer = max(season_stats, key=lambda s: s.total_points_for)
        awards += f"⚡ **Highest Scoring Team**: {highest_scorer.team_name}\n"
        awards += f"   {highest_scorer.total_points_for:.1f} total points ({highest_scorer.average_points_for:.1f} PPG)\n\n"

        # Most consistent
        most_consistent = min(season_stats, key=lambda s: s.points_std_dev)
        awards += f"📊 **Most Consistent**: {most_consistent.team_name}\n"
        awards += f"   Standard deviation of {most_consistent.points_std_dev:.1f} points\n\n"

        # Boom or bust
        boom_bust = max(season_stats, key=lambda s: s.points_std_dev)
        awards += f"🎢 **Boom or Bust Award**: {boom_bust.team_name}\n"
        awards += f"   Standard deviation of {boom_bust.points_std_dev:.1f} points\n"
        awards += f"   High: {boom_bust.highest_score:.1f}, Low: {boom_bust.lowest_score:.1f}\n\n"

        # Best streak
        best_streak_team = max(season_stats, key=lambda s: s.longest_win_streak)
        if best_streak_team.longest_win_streak > 0:
            awards += f"🔥 **Hottest Streak**: {best_streak_team.team_name}\n"
            awards += f"   {best_streak_team.longest_win_streak} game win streak\n\n"

        # Worst streak
        worst_streak_team = max(season_stats, key=lambda s: s.longest_loss_streak)
        if worst_streak_team.longest_loss_streak > 0:
            awards += f"💀 **Roughest Patch**: {worst_streak_team.team_name}\n"
            awards += f"   {worst_streak_team.longest_loss_streak} game losing streak\n\n"

        return awards

    def _generate_season_commentary(self, season_stats: List[SeasonTeamStats], weeks: int) -> str:
        """Generate narrative commentary about the season."""

        commentary = "🎤 **SEASON RECAP COMMENTARY** 🎤\n\n"

        champion = season_stats[0]
        commentary += f"🏆 {champion.team_name} takes the championship with a {champion.record} record! "
        commentary += f"They averaged {champion.average_points_for:.1f} points per game "

        if champion.total_points_for == max(s.total_points_for for s in season_stats):
            commentary += "and led the league in total scoring. Dominant performance!\n\n"
        else:
            commentary += "with clutch performances when it mattered most.\n\n"

        # Consistency analysis
        most_consistent = min(season_stats, key=lambda s: s.points_std_dev)
        most_volatile = max(season_stats, key=lambda s: s.points_std_dev)

        commentary += f"📊 {most_consistent.team_name} was the model of consistency with just {most_consistent.points_std_dev:.1f} points "
        commentary += f"of standard deviation, while {most_volatile.team_name} had the wildest ride "
        commentary += f"with {most_volatile.points_std_dev:.1f} points of variance week to week.\n\n"

        # Close race analysis
        if len(season_stats) >= 2:
            top_two_diff = season_stats[0].wins - season_stats[1].wins
            if top_two_diff <= 1:
                commentary += f"🔥 The race for the championship was TIGHT! Just {top_two_diff} game(s) separated "
                commentary += f"{season_stats[0].team_name} and {season_stats[1].team_name}.\n\n"

        # Streak narratives
        big_win_streaks = [s for s in season_stats if s.longest_win_streak >= 4]
        big_loss_streaks = [s for s in season_stats if s.longest_loss_streak >= 4]

        if big_win_streaks:
            commentary += "🔥 **Hot Streaks**: "
            commentary += ", ".join(f"{s.team_name} ({s.longest_win_streak}W)" for s in big_win_streaks)
            commentary += "\n\n"

        if big_loss_streaks:
            commentary += "💀 **Cold Streaks**: "
            commentary += ", ".join(f"{s.team_name} ({s.longest_loss_streak}L)" for s in big_loss_streaks)
            commentary += "\n\n"

        # Final thoughts
        commentary += "🎊 **Season Wrap-Up**\n"
        commentary += f"What a {weeks}-week journey! From draft day dreams to championship glory, "
        commentary += "this season had it all. Thanks to all managers for a great season, "
        commentary += "and we'll see you next year for another round of fantasy football madness! 🏈\n"

        return commentary

    def _generate_performance_analysis(self, all_performances: List[PlayerPerformance]) -> str:
        """Generate analysis of player performances across all matchups."""
        if not all_performances:
            return ""
        
        analysis = "⭐ **PLAYER PERFORMANCE ANALYSIS** ⭐\n"
        
        # Sort by points
        sorted_players = sorted(all_performances, key=lambda x: x.points, reverse=True)
        
        # Top performers
        analysis += "\n🔥 **Week's Top Performers:**\n"
        for i, player in enumerate(sorted_players[:5], 1):
            performance_vs_projection = player.points - player.projected
            if performance_vs_projection > 5:
                trend = " 📈 (Beat projection)"
            elif performance_vs_projection < -5:
                trend = " 📉 (Under projection)"
            else:
                trend = ""
            analysis += f"  {i}. {player.name} ({player.team}) - {player.points:.1f} pts{trend}\n"
        
        # Biggest disappointments
        analysis += "\n💔 **Biggest Disappointments:**\n"
        disappointing = [p for p in sorted_players if p.projected > 10 and p.points < p.projected - 5]
        disappointing.sort(key=lambda x: x.projected - x.points, reverse=True)
        
        for i, player in enumerate(disappointing[:3], 1):
            underperformance = player.projected - player.points
            analysis += f"  {i}. {player.name} ({player.team}) - {player.points:.1f} pts (Expected {player.projected:.1f}, -{underperformance:.1f})\n"
        
        # Position analysis
        positions = {}
        for player in all_performances:
            pos = player.slot_position
            if pos not in positions:
                positions[pos] = []
            positions[pos].append(player)
        
        analysis += "\n📊 **Position Averages:**\n"
        for pos, players in positions.items():
            if pos not in ['BENCH', 'IR'] and players:
                avg_points = sum(p.points for p in players) / len(players)
                analysis += f"  {pos}: {avg_points:.1f} avg points ({len(players)} players)\n"
        
        return analysis + "\n"
    
    def _generate_enhanced_commentary(self, matchup_results: List[MatchupResult], 
                                    high_score: float, low_score: float, 
                                    closest_margin: float, blowout_margin: float) -> str:
        """Generate enhanced commentary with insights about matchups."""
        commentary = "🎤 **WEEK INSIGHTS & COMMENTARY** 🎤\n"
        
        if high_score > 150:
            commentary += f"🚀 Someone absolutely DOMINATED this week with {high_score:.1f} points! That's championship-caliber scoring.\n\n"
        elif high_score > 130:
            commentary += f"👏 Solid performance from our week's leader with {high_score:.1f} points. Well-balanced lineup execution.\n\n"
        else:
            commentary += f"😬 Even our highest scorer only managed {high_score:.1f} points. Rough week across the league!\n\n"
        
        if low_score < 80:
            commentary += f"💔 Someone scored just {low_score:.1f} points. Time to hit the waiver wire HARD!\n\n"
        elif low_score < 100:
            commentary += f"📉 {low_score:.1f} points for our week's lowest. Not ideal, but salvageable.\n\n"
        
        # Analyze close games and blowouts
        close_games = [r for r in matchup_results if r.margin < 10]
        blowouts = [r for r in matchup_results if r.margin > 25]
        
        if close_games:
            commentary += f"🎢 We had {len(close_games)} nail-biting finish(es) this week! Fantasy football at its finest.\n\n"
        
        if blowouts:
            commentary += f"💥 {len(blowouts)} complete beatdown(s) this week. Sometimes the fantasy gods are merciless.\n\n"
        
        # Look for interesting patterns
        bench_heroes = []
        for result in matchup_results:
            for team in [result.winner, result.loser]:
                bench_top = [p for p in team.bench_roster if p.points > 15]
                if bench_top:
                    bench_heroes.extend([(team.owner_name, p) for p in bench_top])
        
        if bench_heroes:
            commentary += "🪑 **Bench Regrets:** Some managers are questioning their lineup decisions...\n"
            for owner, player in bench_heroes[:3]:
                commentary += f"  {owner} left {player.name}'s {player.points:.1f} points on the bench\n"
            commentary += "\n"
        
        # Weekly wisdom
        wisdom = [
            "Remember: Fantasy football is 90% luck, 10% research, and 100% second-guessing your decisions.",
            "The waiver wire: where championship dreams are born and season hopes go to die.",
            "Starting your opponent's defense against your own QB is peak fantasy strategy.",
            "That player you dropped last week? They're definitely going off on someone else's team.",
            "Fantasy football: making you root against your favorite team since forever.",
            "The bench always knows what the starting lineup should have been.",
            "Weather reports become more important than actual news during fantasy season."
        ]
        
        import random
        commentary += f"💡 **Weekly Wisdom:** {random.choice(wisdom)}\n\n"
        
        # Season outlook
        commentary += "🔮 **Looking Ahead:**\n"
        commentary += "Check those waiver wires, adjust those lineups, and remember - it's a marathon, not a sprint!\n"
        commentary += "Next week brings new opportunities and, inevitably, new heartbreak. Stay strong, fantasy warriors! 💪\n"
        
        return commentary
    
    def _generate_commentary(self, high_score: float, low_score: float, 
                           closest_margin: float, blowout_margin: float) -> str:
        """Generate fun commentary based on week stats."""
        commentary = "\n🎤 **COMMISSIONER'S CORNER** 🎤\n"
        
        if high_score > 150:
            commentary += f"🚀 Someone absolutely WENT OFF this week with {high_score:.1f} points! That's championship-level scoring right there.\n\n"
        elif high_score > 130:
            commentary += f"👏 Solid week from our high scorer with {high_score:.1f} points. Clean, efficient, beautiful.\n\n"
        else:
            commentary += f"😬 Even our week's best only managed {high_score:.1f} points. Rough week for everyone!\n\n"
        
        if low_score < 80:
            commentary += f"💔 Somebody scored {low_score:.1f} points and is probably questioning all their life choices right now.\n\n"
        elif low_score < 100:
            commentary += f"📉 {low_score:.1f} points for the week's low score. Hey, at least you didn't get shut out!\n\n"
        
        if closest_margin < 2:
            commentary += f"🎢 We had a game decided by {closest_margin:.1f} points! That's why they play the games, folks.\n\n"
        
        if blowout_margin > 50:
            commentary += f"☠️ Someone got absolutely demolished by {blowout_margin:.1f} points. That's not just a loss, that's a war crime.\n\n"
        
        # Add weekly wisdom
        wisdom = [
            "Remember: Fantasy football is 90% luck and 10% complaining about the 90% luck.",
            "Pro tip: Your bench players will always outscore your starters. It's science.",
            "The waiver wire is where dreams go to die... and sometimes get resurrected!",
            "Starting your defense against your own QB is the ultimate power move.",
            "Fantasy football: Where you root against your favorite team's running back."
        ]
        
        import random
        commentary += f"💡 **Weekly Wisdom:** {random.choice(wisdom)}\n"
        
        return commentary

def main():
    """
    ESPN Fantasy Football Recap Generator - Weekly and Season Recaps
    """
    import argparse

    # Configuration - replace with your league details
    LEAGUE_ID = "363044175"  # Found in your ESPN fantasy URL
    SEASON = 2025

    # For private leagues, you'll need these cookies from your browser
    SWID = os.getenv('ESPN_SWID')  # Optional, for private leagues
    ESPN_S2 = os.getenv('ESPN_S2')  # Optional, for private leagues

    # Create argument parser
    parser = argparse.ArgumentParser(description='ESPN Fantasy Football Recap Generator')
    parser.add_argument('week', type=int, nargs='?', help='Week number (1-18) for weekly recap')
    parser.add_argument('--season', action='store_true', help='Generate full season recap')
    parser.add_argument('--weeks', type=int, default=18, help='Number of weeks for season recap (default: 18)')
    parser.add_argument('--test-api', action='store_true', help='Test ESPN API for transaction data availability')
    parser.add_argument('--test-api-deep', action='store_true', help='Comprehensive search for transaction endpoints (tests many alternatives)')
    parser.add_argument('--inspect-transactions', action='store_true', help='Inspect the structure of transaction data found in ESPN API')
    parser.add_argument('--fetch-transactions', action='store_true', help='Fetch and display all transactions from the season')

    args = parser.parse_args()

    # Create the agent
    agent = ESPNFantasyAgent(LEAGUE_ID, SEASON, SWID, ESPN_S2)

    try:
        if args.test_api:
            # Test transaction API availability
            print("Testing ESPN API for transaction data...")
            print("This will test multiple API views to check for waiver/trade data.\n")

            results = agent.test_transaction_views()

            print("\n" + "="*60)
            print("TRANSACTION API TEST RESULTS")
            print("="*60)

            for view, result in results.items():
                if result.get('available'):
                    print(f"\n✓ {view}: Available")
                    print(f"  - Size: {result['content_size']:,} bytes")
                    if result.get('transaction_keys'):
                        print(f"  - Transaction keys found: {result['transaction_keys']}")
                    print(f"  - Top-level keys: {result['sample_keys']}")
                else:
                    print(f"\n✗ {view}: Not Available")
                    print(f"  - Error: {result.get('error', 'Unknown')}")

            print("\n" + "="*60)
            print("RECOMMENDATION:")
            available_views = [v for v, r in results.items() if r.get('available')]
            if available_views:
                print(f"✓ Transaction data available via: {', '.join(available_views)}")
                print("  You can implement full transaction analysis!")
            else:
                print("✗ No transaction data found in tested views.")
                print("  Transaction features may not be available for this league.")
            print("="*60)

        elif args.test_api_deep:
            # Comprehensive transaction endpoint search
            print("="*60)
            print("COMPREHENSIVE TRANSACTION ENDPOINT SEARCH")
            print("="*60)
            print("This will test many alternative ESPN API endpoints to find transaction data.")
            print("This may take 1-2 minutes due to rate limiting...\n")

            results = agent.test_alternative_transaction_endpoints()

            print("\n" + "="*60)
            print("DETAILED RESULTS")
            print("="*60)

            found_any = False
            for test_name, result in results.items():
                if result.get('transaction_indicators', {}).get('found'):
                    print(f"\n🎯 {test_name}: TRANSACTION DATA FOUND!")
                    print(f"   Size: {result['content_size']:,} bytes")
                    print(f"   Locations: {result['transaction_indicators']['locations']}")
                    print(f"   Sample: {result['transaction_indicators']['sample'][:200]}...")
                    found_any = True
                elif result.get('available'):
                    print(f"\n○ {test_name}: Available (no transaction data)")
                    print(f"   Size: {result['content_size']:,} bytes")
                    print(f"   Keys: {result['top_level_keys']}")
                else:
                    print(f"\n✗ {test_name}: Not available")
                    if 'error' in result:
                        print(f"   Error: {result['error']}")

            print("\n" + "="*60)
            print("FINAL CONCLUSION")
            print("="*60)
            if found_any:
                print("✓ Transaction data IS available!")
                print("  You can proceed with implementing transaction analysis (Phase 4)")
            else:
                print("✗ No transaction data found in any tested endpoint.")
                print("  ESPN API may not expose transaction history for this league.")
                print("  Recommendation: Skip Phase 4 (transactions) and complete roster optimization only.")
            print("="*60)

        elif args.inspect_transactions:
            # Inspect transaction data structure
            print("="*60)
            print("INSPECTING TRANSACTION DATA STRUCTURE")
            print("="*60)
            print("This will examine the structure of transaction data in ESPN API responses.\n")

            result = agent.inspect_transaction_data_structure()

            print("\n" + "="*60)
            print("INSPECTION RESULTS")
            print("="*60)

            if 'error' in result:
                print(f"✗ Error: {result['error']}")
            else:
                print(f"\nTotal Players: {result['total_players']}")
                print(f"Players with Transaction History: {result['players_with_transactions']}")

                if result['sample_transactions']:
                    print(f"\nSample Transaction Data:")
                    for sample in result['sample_transactions']:
                        print(f"\n  Player: {sample['player_name']}")
                        print(f"  Team ID: {sample['onTeamId']}")
                        print(f"  Transactions: {sample['transaction_count']}")

                print("\nSee logs above for detailed transaction structure.")

            print("="*60)

        elif args.fetch_transactions:
            # Fetch all transactions
            print("="*60)
            print("FETCHING ALL TRANSACTIONS")
            print("="*60)
            print("This will fetch all transactions from the ESPN API...\n")

            transactions = agent.get_all_transactions()

            print("\n" + "="*60)
            print("TRANSACTION SUMMARY")
            print("="*60)

            if not transactions:
                print("✗ No transactions found")
            else:
                print(f"\nTotal Transactions: {len(transactions)}")

                # Group by type
                by_type = {}
                for trans in transactions:
                    trans_type = trans['type']
                    if trans_type not in by_type:
                        by_type[trans_type] = []
                    by_type[trans_type].append(trans)

                print(f"\nBy Type:")
                for trans_type, trans_list in sorted(by_type.items()):
                    print(f"  {trans_type}: {len(trans_list)}")

                # Show sample non-DRAFT transactions
                print(f"\nSample Non-Draft Transactions:")
                shown = 0
                for trans in transactions:
                    if trans['type'] != 'DRAFT' and shown < 5:
                        print(f"\n  Week {trans['scoring_period']}: {trans['type']}")
                        print(f"    Team ID: {trans['team_id']}")
                        print(f"    Player ID: {trans['player_id']}")
                        print(f"    Item Type: {trans['item_type']}")
                        print(f"    From Team: {trans['from_team_id']} → To Team: {trans['to_team_id']}")
                        shown += 1

            print("="*60)

        elif args.season:
            # Generate season recap
            print(f"Generating season recap for {args.weeks} weeks...")
            print("This may take a few minutes as we collect all weekly data...")

            simple_recap, enhanced_recap = agent.generate_season_recap(args.weeks)

            # Save both formats
            simple_file = "season_recap.txt"
            enhanced_file = "season_recap_detailed.txt"

            with open(simple_file, 'w', encoding='utf-8') as f:
                f.write(simple_recap)
            print(f"\n✅ Simple recap saved to {simple_file}")

            with open(enhanced_file, 'w', encoding='utf-8') as f:
                f.write(enhanced_recap)
            print(f"✅ Detailed recap saved to {enhanced_file}")

            # Print simple version to console
            print("\n" + "="*60)
            print(simple_recap)

        else:
            # Generate weekly recap (original functionality)
            if args.week:
                week_number = args.week
                if week_number < 1 or week_number > 18:
                    print("Week number must be between 1 and 18")
                    return
            else:
                week_number = agent.get_current_week()

            print(f"Generating recap for Week {week_number}...")
            recap = agent.generate_recap(week_number)
            print(recap)

            filename = f"week_{week_number}_recap.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(recap)
            print(f"\nRecap saved to {filename}")

    except Exception as e:
        print(f"Error: {e}")
        print("\nUsage:")
        print("  Weekly recap:  python fantasy-recap-agent.py [week_number]")
        print("  Season recap:  python fantasy-recap-agent.py --season [--weeks 17]")
        print("\nTroubleshooting tips:")
        print("1. Make sure your league ID is correct")
        print("2. If your league is private, you need SWID and espn_s2 cookies")
        print("3. Check that the season year is correct")

if __name__ == "__main__":
    main()
