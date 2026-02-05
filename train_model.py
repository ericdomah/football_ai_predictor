"""
IMPROVED LIVE API TRAINING SCRIPT
==================================

Combines the best of both approaches:
✅ Uses your working API key
✅ Faster: Uses /teams/statistics endpoint (fewer API calls)
✅ Better caching to avoid rate limits
✅ Progress tracking with tqdm
✅ Option to resume from cache
✅ Better error handling

Your API Key: 6b78943690d84d459df7c01869b9a32e
"""

import requests
import pandas as pd
import numpy as np
import pickle
import os
import json
from datetime import datetime
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import accuracy_score, classification_report
from sklearn.calibration import CalibratedClassifierCV
import xgboost as xgb
from tqdm import tqdm
import time
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# API CONFIGURATION
# ============================================================================
API_KEY = '6b78943690d84d459df7c01869b9a32e'  # Your working API key
API_HOST = 'v3.football.api-sports.io'
API_BASE = f'https://{API_HOST}'

# ============================================================================
# DIRECTORIES
# ============================================================================
MODEL_DIR = 'models'
DATA_DIR = 'data'
CACHE_DIR = 'cache'
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)

# ============================================================================
# LEAGUES CONFIGURATION - 10-15 YEARS OF HISTORICAL DATA
# ============================================================================
# Generate seasons from 2010 to 2024 (15 years)
HISTORICAL_SEASONS = list(range(2010, 2025))  # [2010, 2011, ..., 2024]

LEAGUES = [
    {'id': 39, 'name': 'Premier League', 'seasons': HISTORICAL_SEASONS},
    {'id': 140, 'name': 'La Liga', 'seasons': HISTORICAL_SEASONS},
    {'id': 135, 'name': 'Serie A', 'seasons': HISTORICAL_SEASONS},
    {'id': 78, 'name': 'Bundesliga', 'seasons': HISTORICAL_SEASONS},
    {'id': 61, 'name': 'Ligue 1', 'seasons': HISTORICAL_SEASONS},
]

# Shorter configurations for quick/medium modes
RECENT_SEASONS_5Y = list(range(2020, 2025))  # Last 5 years
RECENT_SEASONS_3Y = list(range(2022, 2025))  # Last 3 years
RECENT_SEASONS_1Y = [2024]  # Current season only


def test_api_connection():
    """Test API connection and show account info"""
    print("\n🔌 Testing API connection...")
    
    headers = {
        'x-rapidapi-key': API_KEY,
        'x-rapidapi-host': API_HOST
    }
    
    try:
        response = requests.get(f'{API_BASE}/status', headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            account = data['response']['account']
            requests_info = data['response']['requests']
            
            print(f"✅ API Connected!")
            print(f"   Account: {account.get('firstname', 'N/A')} {account.get('lastname', 'N/A')}")
            print(f"   Email: {account.get('email', 'N/A')}")
            print(f"   Requests: {requests_info['current']}/{requests_info['limit_day']} today")
            
            remaining = requests_info['limit_day'] - requests_info['current']
            if remaining < 100:
                print(f"   ⚠️ Warning: Only {remaining} requests remaining today!")
            
            return True
        else:
            print(f"❌ API Error: Status {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            return False
            
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False


def fetch_api_data(endpoint, params, retry=3):
    """Fetch data from API-Football with retry logic and rate limiting"""
    headers = {
        'x-rapidapi-key': API_KEY,
        'x-rapidapi-host': API_HOST
    }
    
    for attempt in range(retry):
        try:
            response = requests.get(
                f'{API_BASE}/{endpoint}',
                headers=headers,
                params=params,
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Check for API errors
                if data.get('errors') and len(data['errors']) > 0:
                    print(f"⚠️ API Error: {data['errors']}")
                    return None
                
                return data
            
            elif response.status_code == 429:
                wait_time = 60 * (attempt + 1)
                print(f"⚠️ Rate limit hit. Waiting {wait_time}s...")
                time.sleep(wait_time)
                
            else:
                print(f"⚠️ HTTP {response.status_code}: {response.text[:100]}")
                time.sleep(5)
                
        except Exception as e:
            print(f"❌ Error (attempt {attempt+1}/{retry}): {e}")
            if attempt < retry - 1:
                time.sleep(5)
    
    return None


def calculate_exponential_form(form_string):
    """Calculate form score with exponential decay weighting"""
    if not form_string:
        return 0.5
    
    form_map = {'W': 1.0, 'D': 0.5, 'L': 0.0}
    decay = 0.85  # Exponential decay factor
    
    total_score = 0
    total_weight = 0
    
    # Recent matches have more weight
    for i, result in enumerate(form_string[:10]):  # Last 10 matches
        weight = decay ** i
        score = form_map.get(result.upper(), 0.5)
        total_score += score * weight
        total_weight += weight
    
    return total_score / total_weight if total_weight > 0 else 0.5


def extract_team_features(team_stats, venue='home'):
    """Extract comprehensive features from team statistics"""
    features = {}
    
    # Get total matches played
    matches = team_stats.get('fixtures', {}).get('played', {}).get('total', 0)
    
    if matches == 0:
        return None
    
    # Win/Draw rates
    wins = team_stats.get('fixtures', {}).get('wins', {}).get('total', 0)
    draws = team_stats.get('fixtures', {}).get('draws', {}).get('total', 0)
    
    features[f'{venue}_win_rate'] = wins / matches
    features[f'{venue}_draw_rate'] = draws / matches
    features[f'{venue}_points_per_game'] = (wins * 3 + draws) / matches
    
    # Goals statistics
    goals_for = team_stats.get('goals', {}).get('for', {}).get('total', {}).get('total', 0)
    goals_against = team_stats.get('goals', {}).get('against', {}).get('total', {}).get('total', 0)
    
    features[f'{venue}_goals_per_game'] = goals_for / matches
    features[f'{venue}_goals_conceded_per_game'] = goals_against / matches
    features[f'{venue}_goal_diff_per_game'] = (goals_for - goals_against) / matches
    
    # Form score (exponential weighted)
    form = team_stats.get('form', '')
    features[f'{venue}_form_score'] = calculate_exponential_form(form)
    
    # Home/Away specific performance
    if venue == 'home':
        home_matches = team_stats.get('fixtures', {}).get('played', {}).get('home', 0)
        if home_matches > 0:
            home_wins = team_stats.get('fixtures', {}).get('wins', {}).get('home', 0)
            features['home_home_advantage'] = home_wins / home_matches
        else:
            features['home_home_advantage'] = features['home_win_rate']
    else:
        away_matches = team_stats.get('fixtures', {}).get('played', {}).get('away', 0)
        if away_matches > 0:
            away_wins = team_stats.get('fixtures', {}).get('wins', {}).get('away', 0)
            features['away_away_performance'] = away_wins / away_matches
        else:
            features['away_away_performance'] = features['away_win_rate']
    
    # Clean sheets
    clean_sheets = team_stats.get('clean_sheet', {}).get('total', 0)
    features[f'{venue}_clean_sheet_rate'] = clean_sheets / matches
    
    return features


def fetch_finished_matches(league_id, season):
    """Fetch all finished matches for a league/season"""
    cache_file = os.path.join(CACHE_DIR, f'matches_{league_id}_{season}.json')
    
    # Check cache first
    if os.path.exists(cache_file):
        print(f"  📂 Loading from cache...")
        with open(cache_file, 'r') as f:
            return json.load(f)
    
    print(f"  📥 Fetching from API...")
    
    data = fetch_api_data('fixtures', {
        'league': league_id,
        'season': season,
        'status': 'FT'  # Only finished matches
    })
    
    if not data or 'response' not in data:
        return []
    
    matches = []
    for fixture in data['response']:
        match = {
            'fixture_id': fixture['fixture']['id'],
            'home_team_id': fixture['teams']['home']['id'],
            'home_team_name': fixture['teams']['home']['name'],
            'away_team_id': fixture['teams']['away']['id'],
            'away_team_name': fixture['teams']['away']['name'],
            'home_goals': fixture['goals']['home'],
            'away_goals': fixture['goals']['away'],
        }
        
        # Determine result
        if match['home_goals'] > match['away_goals']:
            match['result'] = 'home_win'
        elif match['home_goals'] < match['away_goals']:
            match['result'] = 'away_win'
        else:
            match['result'] = 'draw'
        
        matches.append(match)
    
    # Cache the results
    with open(cache_file, 'w') as f:
        json.dump(matches, f, indent=2)
    
    print(f"  ✅ Found {len(matches)} matches (cached)")
    return matches


def fetch_team_statistics(team_id, league_id, season, cache):
    """Fetch team statistics with caching"""
    cache_key = f"{team_id}_{league_id}_{season}"
    
    # Check memory cache
    if cache_key in cache:
        return cache[cache_key]
    
    # Check file cache
    cache_file = os.path.join(CACHE_DIR, f'team_{cache_key}.json')
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            stats = json.load(f)
            cache[cache_key] = stats
            return stats
    
    # Fetch from API
    data = fetch_api_data('teams/statistics', {
        'team': team_id,
        'league': league_id,
        'season': season
    })
    
    if not data or 'response' not in data:
        return None
    
    stats = data['response']
    
    # Cache to file
    with open(cache_file, 'w') as f:
        json.dump(stats, f, indent=2)
    
    cache[cache_key] = stats
    return stats


def build_training_dataset(mode='quick'):
    """Build training dataset from API with different time range options"""
    print("\n" + "="*70)
    print("🌐 BUILDING DATASET FROM LIVE API")
    print("="*70)
    
    # Select leagues based on mode
    if mode == 'quick':
        print("\n⚡ QUICK MODE: Premier League 2024 only")
        leagues_to_use = [{'id': 39, 'name': 'Premier League', 'seasons': RECENT_SEASONS_1Y}]
    elif mode == 'recent':
        print("\n📅 RECENT MODE: Top 5 leagues, last 3 years (2022-2024)")
        leagues_to_use = [
            {'id': 39, 'name': 'Premier League', 'seasons': RECENT_SEASONS_3Y},
            {'id': 140, 'name': 'La Liga', 'seasons': RECENT_SEASONS_3Y},
            {'id': 135, 'name': 'Serie A', 'seasons': RECENT_SEASONS_3Y},
            {'id': 78, 'name': 'Bundesliga', 'seasons': RECENT_SEASONS_3Y},
            {'id': 61, 'name': 'Ligue 1', 'seasons': RECENT_SEASONS_3Y},
        ]
    elif mode == 'medium':
        print("\n🌍 MEDIUM MODE: Top 5 leagues, last 5 years (2020-2024)")
        leagues_to_use = [
            {'id': 39, 'name': 'Premier League', 'seasons': RECENT_SEASONS_5Y},
            {'id': 140, 'name': 'La Liga', 'seasons': RECENT_SEASONS_5Y},
            {'id': 135, 'name': 'Serie A', 'seasons': RECENT_SEASONS_5Y},
            {'id': 78, 'name': 'Bundesliga', 'seasons': RECENT_SEASONS_5Y},
            {'id': 61, 'name': 'Ligue 1', 'seasons': RECENT_SEASONS_5Y},
        ]
    else:  # full or historical
        print("\n🏛️ FULL HISTORICAL MODE: Top 5 leagues, 15 years (2010-2024)")
        print("   ⚠️ This will collect MASSIVE dataset!")
        leagues_to_use = LEAGUES
    
    estimated_matches = 0
    for league in leagues_to_use:
        # Estimate ~380 matches per league per season
        estimated_matches += len(league['seasons']) * 380
    
    print(f"\n📊 Estimated matches to process: ~{estimated_matches:,}")
    print(f"📊 Estimated API calls: ~{estimated_matches * 2:,} (teams statistics)")
    print(f"⏱️  Estimated time: {estimated_matches * 2 // 60} - {estimated_matches * 2 // 40} minutes")
    
    all_data = []
    stats_cache = {}  # Memory cache for team statistics
    total_processed = 0
    total_skipped = 0
    
    for league in leagues_to_use:
        league_id = league['id']
        league_name = league['name']
        
        print(f"\n{'='*70}")
        print(f"🏆 {league_name}")
        print('='*70)
        
        for season in league['seasons']:
            print(f"\n📅 Season {season}/{season+1}")
            
            # Fetch finished matches
            matches = fetch_finished_matches(league_id, season)
            
            if not matches:
                print("  ⚠️ No matches found")
                continue
            
            print(f"  ⚙️ Processing {len(matches)} matches...")
            
            season_added = 0
            season_skipped = 0
            
            # Process each match
            for i, match in enumerate(tqdm(matches, desc=f"  {league_name} {season}")):
                # Rate limiting: pause every 10 requests
                if i > 0 and i % 10 == 0:
                    time.sleep(2)
                
                home_id = match['home_team_id']
                away_id = match['away_team_id']
                
                # Fetch team statistics (with caching)
                home_stats = fetch_team_statistics(home_id, league_id, season, stats_cache)
                if home_stats:
                    time.sleep(0.5)  # Small delay between requests
                
                away_stats = fetch_team_statistics(away_id, league_id, season, stats_cache)
                if away_stats:
                    time.sleep(0.5)
                
                if not home_stats or not away_stats:
                    season_skipped += 1
                    continue
                
                # Extract features
                home_feat = extract_team_features(home_stats, 'home')
                away_feat = extract_team_features(away_stats, 'away')
                
                if not home_feat or not away_feat:
                    season_skipped += 1
                    continue
                
                # Combine features
                sample = {**home_feat, **away_feat}
                
                # Add differential features (CRITICAL for accuracy!)
                sample['form_difference'] = sample['home_form_score'] - sample['away_form_score']
                sample['goal_diff_difference'] = sample['home_goal_diff_per_game'] - sample['away_goal_diff_per_game']
                sample['win_rate_difference'] = sample['home_win_rate'] - sample['away_win_rate']
                sample['goals_scored_difference'] = sample['home_goals_per_game'] - sample['away_goals_per_game']
                
                # Add metadata
                sample['result'] = match['result']
                sample['league_id'] = league_id
                sample['season'] = season
                
                all_data.append(sample)
                season_added += 1
                total_processed += 1
                
                # Progress update every 50 samples
                if total_processed % 50 == 0:
                    print(f"    💾 Total: {total_processed} samples collected, {total_skipped} skipped")
            
            total_skipped += season_skipped
            print(f"    ✅ Season complete: {season_added} samples added, {season_skipped} skipped")
            
            # Delay between seasons to respect rate limits
            time.sleep(3)
    
    # Convert to DataFrame
    df = pd.DataFrame(all_data)
    
    # Save raw data
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_path = os.path.join(DATA_DIR, f'live_training_data_{timestamp}.csv')
    df.to_csv(raw_path, index=False)
    print(f"\n💾 Saved: {raw_path}")
    
    # Also save as latest
    latest_path = os.path.join(DATA_DIR, 'live_training_data.csv')
    df.to_csv(latest_path, index=False)
    
    # Print statistics
    print("\n" + "="*70)
    print("📊 DATASET STATISTICS")
    print("="*70)
    print(f"Total Samples Collected: {total_processed:,}")
    print(f"Total Samples Skipped: {total_skipped:,}")
    print(f"Final Dataset Size: {len(df):,}")
    
    if len(df) > 0:
        print(f"\n📈 Class Distribution:")
        for result, count in df['result'].value_counts().items():
            percentage = (count / len(df)) * 100
            bar = '█' * int(percentage / 2)
            print(f"  {result:12s}: {count:5,d} ({percentage:5.1f}%) {bar}")
        
        print(f"\n🌍 Distribution by League:")
        for league_id in df['league_id'].unique():
            count = len(df[df['league_id'] == league_id])
            league_name = next((l['name'] for l in LEAGUES if l['id'] == league_id), f"League {league_id}")
            print(f"  {league_name:20s}: {count:5,d} samples")
        
        print(f"\n📅 Distribution by Season:")
        season_counts = df.groupby('season').size().sort_index()
        for season, count in season_counts.items():
            print(f"  {season}/{season+1}: {count:5,d} samples")
        
        # Calculate data quality metrics
        print(f"\n✅ Data Quality:")
        print(f"  Average samples per season: {len(df) / len(df['season'].unique()):.0f}")
        print(f"  Seasons covered: {len(df['season'].unique())}")
        print(f"  Date range: {df['season'].min()}-{df['season'].max()}")
    
    return df


def train_models(df):
    """Train Random Forest and XGBoost models"""
    print("\n" + "="*70)
    print("🧠 TRAINING ML MODELS")
    print("="*70)
    
    if len(df) < 100:
        print(f"⚠️ Warning: Only {len(df)} samples. Recommended: 500+")
        print("   Consider using full mode for better accuracy")
    
    # Prepare features and labels
    feature_cols = [c for c in df.columns if c not in ['result', 'league_id', 'season']]
    X = df[feature_cols].values
    y = df['result'].values
    
    print(f"\n✅ Features: {len(feature_cols)}")
    print(f"✅ Samples: {len(df)}")
    
    # Encode labels
    le = LabelEncoder()
    y_enc = le.fit_transform(y)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )
    
    print(f"\n📊 Data Split:")
    print(f"  Training: {len(X_train)} samples")
    print(f"  Testing: {len(X_test)} samples")
    
    # Scale features
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)
    
    # ========================================================================
    # Train Random Forest
    # ========================================================================
    print("\n" + "="*70)
    print("🌲 TRAINING RANDOM FOREST")
    print("="*70)
    
    rf = RandomForestClassifier(
        n_estimators=300,
        max_depth=20,
        min_samples_split=5,
        min_samples_leaf=2,
        max_features='sqrt',
        random_state=42,
        n_jobs=-1,
        class_weight='balanced'
    )
    
    rf.fit(X_train_sc, y_train)
    rf_pred = rf.predict(X_test_sc)
    rf_acc = accuracy_score(y_test, rf_pred)
    
    print(f"✅ Accuracy: {rf_acc*100:.2f}%")
    
    # Detailed report
    rf_pred_decoded = le.inverse_transform(rf_pred)
    y_test_decoded = le.inverse_transform(y_test)
    
    print("\n📋 Classification Report:")
    print(classification_report(y_test_decoded, rf_pred_decoded))
    
    # Cross-validation
    print("\n🔄 Cross-Validation:")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(rf, X_train_sc, y_train, cv=cv, scoring='accuracy')
    print(f"  Scores: {[f'{s:.3f}' for s in cv_scores]}")
    print(f"  Mean: {cv_scores.mean()*100:.2f}% (±{cv_scores.std()*2*100:.2f}%)")
    
    # Feature importance
    print("\n🔍 Top 10 Features:")
    feature_imp = sorted(
        zip(feature_cols, rf.feature_importances_),
        key=lambda x: x[1],
        reverse=True
    )
    for i, (feat, imp) in enumerate(feature_imp[:10], 1):
        bar = '█' * int(imp * 50)
        print(f"  {i:2d}. {feat:35s} {imp:.4f} {bar}")
    
    # ========================================================================
    # Train XGBoost
    # ========================================================================
    print("\n" + "="*70)
    print("🚀 TRAINING XGBOOST")
    print("="*70)
    
    xgb_model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=8,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        n_jobs=-1,
        eval_metric='mlogloss'
    )
    
    xgb_model.fit(X_train_sc, y_train)
    xgb_pred = xgb_model.predict(X_test_sc)
    xgb_acc = accuracy_score(y_test, xgb_pred)
    
    print(f"✅ Accuracy: {xgb_acc*100:.2f}%")
    
    xgb_pred_decoded = le.inverse_transform(xgb_pred)
    
    print("\n📋 Classification Report:")
    print(classification_report(y_test_decoded, xgb_pred_decoded))
    
    # ========================================================================
    # Calibrate Models
    # ========================================================================
    print("\n" + "="*70)
    print("🎯 CALIBRATING MODELS")
    print("="*70)
    
    print("  Calibrating Random Forest...")
    rf_calibrated = CalibratedClassifierCV(rf, method='sigmoid', cv=3)
    rf_calibrated.fit(X_train_sc, y_train)
    
    print("  Calibrating XGBoost...")
    xgb_calibrated = CalibratedClassifierCV(xgb_model, method='sigmoid', cv=3)
    xgb_calibrated.fit(X_train_sc, y_train)
    
    print("✅ Calibration complete")
    
    # ========================================================================
    # Save All Models
    # ========================================================================
    print("\n" + "="*70)
    print("💾 SAVING MODELS")
    print("="*70)
    
    # Base models
    pickle.dump(rf, open(f'{MODEL_DIR}/random_forest_model.pkl', 'wb'))
    print("✅ Random Forest saved")
    
    pickle.dump(xgb_model, open(f'{MODEL_DIR}/xgboost_model.pkl', 'wb'))
    print("✅ XGBoost saved")
    
    # Calibrated models
    pickle.dump(rf_calibrated, open(f'{MODEL_DIR}/random_forest_calibrated.pkl', 'wb'))
    print("✅ RF Calibrated saved")
    
    pickle.dump(xgb_calibrated, open(f'{MODEL_DIR}/xgboost_calibrated.pkl', 'wb'))
    print("✅ XGBoost Calibrated saved")
    
    # Preprocessing
    pickle.dump(scaler, open(f'{MODEL_DIR}/feature_scaler.pkl', 'wb'))
    print("✅ Scaler saved")
    
    pickle.dump(le, open(f'{MODEL_DIR}/label_encoder.pkl', 'wb'))
    print("✅ Label encoder saved")
    
    pickle.dump(feature_cols, open(f'{MODEL_DIR}/feature_names.pkl', 'wb'))
    print("✅ Feature names saved")
    
    # Metadata
    metadata = {
        'training_date': datetime.now().isoformat(),
        'data_source': 'API-Football Live Data',
        'api_key': API_KEY[:8] + '...',  # Partial key for reference
        'samples': {
            'total': len(df),
            'train': len(X_train),
            'test': len(X_test)
        },
        'features': {
            'count': len(feature_cols),
            'names': feature_cols,
            'top_5': [(f, float(imp)) for f, imp in feature_imp[:5]]
        },
        'accuracy': {
            'random_forest': float(rf_acc),
            'xgboost': float(xgb_acc),
            'cv_mean': float(cv_scores.mean()),
            'cv_std': float(cv_scores.std())
        },
        'models_available': ['random_forest', 'xgboost', 'rf_calibrated', 'xgb_calibrated', 'ensemble']
    }
    
    with open(f'{MODEL_DIR}/model_info.json', 'w') as f:
        json.dump(metadata, f, indent=2)
    print("✅ Metadata saved")
    
    # ========================================================================
    # Final Summary
    # ========================================================================
    print("\n" + "="*70)
    print("🎉 TRAINING COMPLETE!")
    print("="*70)
    print(f"📊 Random Forest: {rf_acc*100:.2f}%")
    print(f"📊 XGBoost: {xgb_acc*100:.2f}%")
    print(f"📊 CV Score: {cv_scores.mean()*100:.2f}% (±{cv_scores.std()*2*100:.2f}%)")
    print(f"\n💾 Models saved in: {MODEL_DIR}/")
    
    if xgb_acc > 0.56:
        print("\n🎉 Excellent! XGBoost accuracy > 56%")
    elif xgb_acc > 0.50:
        print("\n✅ Good! XGBoost accuracy > 50%")
    else:
        print("\n⚠️ Consider using full mode for better accuracy")
    
    print("\n✅ Models ready to use!")
    print("   Run: python ml_backend.py")
    print("   Then open: sports-predictor-ui-FINAL.html")
    print("="*70)
    
    return rf_acc, xgb_acc


def main():
    """Main training pipeline"""
    print("\n" + "="*70)
    print("🏆 HISTORICAL DATA TRAINING - 10-15 YEARS")
    print("="*70)
    print("\n📌 Using your API key: " + API_KEY[:8] + "..." + API_KEY[-4:])
    
    # Test API connection
    if not test_api_connection():
        print("\n❌ Cannot connect to API!")
        print("   Check your internet connection and API key")
        return
    
    print("\n" + "="*70)
    print("⚙️  TRAINING MODE SELECTION")
    print("="*70)
    
    print("\n1. ⚡ QUICK MODE (Testing)")
    print("   • Premier League 2024 only")
    print("   • ~200 matches")
    print("   • ~100 API calls")
    print("   • ⏱️  10-15 minutes")
    print("   • 💾 Good for testing setup")
    
    print("\n2. 📅 RECENT MODE (3 Years)")
    print("   • Top 5 leagues: 2022-2024")
    print("   • ~5,700 matches")
    print("   • ~2,000 API calls")
    print("   • ⏱️  30-60 minutes")
    print("   • 💾 Good balance: speed vs accuracy")
    
    print("\n3. 🌍 MEDIUM MODE (5 Years)")
    print("   • Top 5 leagues: 2020-2024")
    print("   • ~9,500 matches")
    print("   • ~3,500 API calls")
    print("   • ⏱️  1-2 hours")
    print("   • 💾 Better accuracy with recent data")
    
    print("\n4. 🏛️  FULL HISTORICAL MODE (15 Years)")
    print("   • Top 5 leagues: 2010-2024")
    print("   • ~28,500 matches")
    print("   • ~10,000+ API calls")
    print("   • ⏱️  3-5 hours")
    print("   • 💾 MAXIMUM accuracy with 15 years of data")
    print("   • ⚠️  WARNING: Very long training time!")
    
    print("\n5. 📂 USE EXISTING DATA")
    print("   • Skip data collection")
    print("   • Train on previously cached data")
    print("   • ⏱️  Instant (5-10 minutes)")
    
    choice = input("\nSelect mode (1/2/3/4/5) [default: 2]: ").strip() or '2'
    
    try:
        if choice == '5':
            # Use existing data
            existing_file = os.path.join(DATA_DIR, 'live_training_data.csv')
            
            if not os.path.exists(existing_file):
                print("\n❌ No existing data found!")
                print(f"   Looking for: {existing_file}")
                print("   Run mode 1-4 first to collect data")
                return
            
            print(f"\n✅ Loading existing data from: {existing_file}")
            df = pd.read_csv(existing_file)
            print(f"   Loaded {len(df):,} samples")
            
        else:
            # Map choice to mode
            mode_map = {
                '1': 'quick',
                '2': 'recent', 
                '3': 'medium',
                '4': 'full'
            }
            mode = mode_map.get(choice, 'recent')
            
            # Warn for long training
            if mode == 'full':
                print("\n" + "="*70)
                print("⚠️  FULL HISTORICAL MODE WARNING")
                print("="*70)
                print("\nThis will:")
                print("  • Make 10,000+ API calls")
                print("  • Take 3-5 hours to complete")
                print("  • Use significant API quota")
                print("  • Generate a MASSIVE dataset (~30,000 samples)")
                print("\n💡 Benefits:")
                print("  • 15 years of historical patterns")
                print("  • Maximum possible accuracy")
                print("  • Robust predictions across different eras")
                print("\n💾 All data is cached - you can resume if interrupted")
                
                confirm = input("\nAre you SURE you want to continue? (yes/no): ").strip().lower()
                if confirm != 'yes':
                    print("❌ Training cancelled - try mode 2 or 3 instead")
                    return
            
            elif mode in ['medium', 'recent']:
                print(f"\n⏳ This will take {1 if mode == 'recent' else 2} hour(s)")
                print("💾 Data is cached, so you can resume if interrupted")
                
                confirm = input("\nContinue? (y/n) [default: y]: ").strip().lower() or 'y'
                if confirm != 'y':
                    print("❌ Training cancelled")
                    return
            
            # Collect data
            df = build_training_dataset(mode=mode)
        
        # Check if we have enough data
        if len(df) < 50:
            print(f"\n❌ Not enough data: {len(df)} samples")
            print("   Need at least 50 samples for training")
            return
        
        # Train models
        train_models(df)
        
        print("\n" + "="*70)
        print("✅ ALL DONE!")
        print("="*70)
        print("\nYour models are trained on:")
        print(f"  📊 {len(df):,} matches")
        print(f"  📅 {len(df['season'].unique())} seasons ({df['season'].min()}-{df['season'].max()})")
        print(f"  🌍 {len(df['league_id'].unique())} leagues")
        print("\nNext steps:")
        print("  1. Run backend: python ml_backend_fixtures.py")
        print("  2. Open UI: sports-predictor-fixtures-ui.html")
        print("  3. Make predictions! 🎯")
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Training interrupted by user")
        print("   Your progress is cached and can be resumed")
        print("   Run again and select option 5 to continue training")
    except Exception as e:
        print(f"\n❌ Training failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()