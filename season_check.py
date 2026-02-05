"""
Debug script to check what seasons are available for different leagues
"""

import requests

API_KEY = '6b78943690d84d459df7c01869b9a32e'
API_HOST = 'v3.football.api-sports.io'

headers = {
    'x-rapidapi-key': API_KEY,
    'x-rapidapi-host': API_HOST
}

def check_league_seasons(league_id, league_name):
    """Check what seasons are available for a league"""
    print(f"\n{'='*60}")
    print(f"🔍 Checking: {league_name} (ID: {league_id})")
    print('='*60)
    
    # Try different seasons
    seasons_to_try = [2024, 2023, 2022, 2021]
    
    for season in seasons_to_try:
        try:
            url = f'https://{API_HOST}/teams'
            params = {
                'league': league_id,
                'season': season
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('response') and len(data['response']) > 0:
                    num_teams = len(data['response'])
                    print(f"  ✅ Season {season}: {num_teams} teams available")
                else:
                    print(f"  ❌ Season {season}: No teams found")
            else:
                print(f"  ❌ Season {season}: API error {response.status_code}")
        
        except Exception as e:
            print(f"  ❌ Season {season}: Error - {e}")

def check_current_season():
    """Check what the current season actually is"""
    print("\n" + "="*60)
    print("🔍 Checking Current Season from API")
    print("="*60)
    
    try:
        # Get leagues info which includes current season
        url = f'https://{API_HOST}/leagues'
        params = {'id': 39}  # Premier League
        
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('response') and len(data['response']) > 0:
                league_data = data['response'][0]
                seasons = league_data.get('seasons', [])
                
                print("\n📅 Available Seasons for Premier League:")
                for season in seasons:
                    year = season.get('year')
                    current = season.get('current', False)
                    start = season.get('start')
                    end = season.get('end')
                    
                    status = "🟢 CURRENT" if current else ""
                    print(f"  Season {year}: {start} to {end} {status}")
                
                # Find current season
                current_seasons = [s for s in seasons if s.get('current')]
                if current_seasons:
                    current_year = current_seasons[0].get('year')
                    print(f"\n✅ Current season in API: {current_year}")
                    return current_year
    
    except Exception as e:
        print(f"Error: {e}")
    
    return None

def main():
    print("\n" + "="*60)
    print("🏆 API SEASON AVAILABILITY CHECKER")
    print("="*60)
    
    # Check current season
    current_season = check_current_season()
    
    if current_season:
        print(f"\n💡 You should use season={current_season} in your app")
    
    # Check different leagues
    leagues = [
        (39, "Premier League (England)"),
        (140, "La Liga (Spain)"),
        (135, "Serie A (Italy)"),
        (78, "Bundesliga (Germany)"),
        (61, "Ligue 1 (France)")
    ]
    
    for league_id, league_name in leagues:
        check_league_seasons(league_id, league_name)
    
    print("\n" + "="*60)
    print("✅ CHECK COMPLETE!")
    print("="*60)
    print("\nRecommendation:")
    if current_season:
        print(f"Use season={current_season} in your frontend")
    else:
        print("Try season=2023 if 2024 doesn't work")

if __name__ == '__main__':
    main()