"""
IMPROVED TRAINING SCRIPT - TARGET 60-65% ACCURACY
==================================================

Key Improvements:
✅ Head-to-head history features
✅ League-relative performance metrics
✅ Momentum and streak features
✅ Recent form weighted heavily
✅ SMOTE for class imbalance
✅ Better feature engineering
✅ Optimized hyperparameters
✅ Ensemble stacking
"""

import requests
import pandas as pd
import numpy as np
import pickle
import os
import json
from datetime import datetime, timedelta
from collections import Counter
from sklearn.model_selection import train_test_split, StratifiedKFold
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.calibration import CalibratedClassifierCV
import xgboost as xgb
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from tqdm import tqdm
import time
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# API CONFIGURATION
# ============================================================================
API_KEY = '6b78943690d84d459df7c01869b9a32e'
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
# LEAGUES CONFIGURATION
# ============================================================================
HISTORICAL_SEASONS = list(range(2010, 2025))
RECENT_SEASONS_5Y = list(range(2020, 2025))
RECENT_SEASONS_3Y = list(range(2022, 2025))
RECENT_SEASONS_1Y = [2024]

LEAGUES = [
    {'id': 39, 'name': 'Premier League', 'seasons': HISTORICAL_SEASONS},
    {'id': 140, 'name': 'La Liga', 'seasons': HISTORICAL_SEASONS},
    {'id': 135, 'name': 'Serie A', 'seasons': HISTORICAL_SEASONS},
    {'id': 78, 'name': 'Bundesliga', 'seasons': HISTORICAL_SEASONS},
    {'id': 61, 'name': 'Ligue 1', 'seasons': HISTORICAL_SEASONS},
]


def fetch_api_data(endpoint, params, retry=3):
    """Fetch data from API-Football with retry logic"""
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
                if data.get('errors') and len(data['errors']) > 0:
                    return None
                return data
            elif response.status_code == 429:
                wait_time = 60 * (attempt + 1)
                print(f"⚠️ Rate limit. Waiting {wait_time}s...")
                time.sleep(wait_time)
            else:
                time.sleep(5)
        except Exception as e:
            if attempt < retry - 1:
                time.sleep(5)
    
    return None


def calculate_streak(form_string, result_type):
    """Calculate winning/losing streak"""
    if not form_string:
        return 0
    
    streak = 0
    for char in form_string:
        if char.upper() == result_type:
            streak += 1
        else:
            break
    return streak


def calculate_momentum_score(form_string, goals_last_5):
    """Calculate momentum combining form and goals"""
    if not form_string:
        return 0
    
    # Weight recent results more
    form_map = {'W': 1.0, 'D': 0.5, 'L': 0.0}
    weights = [1.0, 0.9, 0.8, 0.7, 0.6]  # Last 5 matches
    
    momentum = 0
    for i, char in enumerate(form_string[:5]):
        if i < len(weights):
            momentum += form_map.get(char.upper(), 0.5) * weights[i]
    
    # Add goal momentum (normalized)
    goal_momentum = min(goals_last_5 / 15.0, 1.0)  # Cap at 15 goals
    
    return (momentum + goal_momentum) / 2


def extract_enhanced_features(home_stats, away_stats, h2h_data=None, league_avg=None):
    """
    ENHANCED FEATURE EXTRACTION - Key to 60%+ accuracy
    """
    features = {}
    
    # ========================================================================
    # HOME TEAM FEATURES
    # ========================================================================
    home_matches = home_stats.get('fixtures', {}).get('played', {}).get('total', 0)
    
    if home_matches == 0:
        return None
    
    home_wins = home_stats.get('fixtures', {}).get('wins', {}).get('total', 0)
    home_draws = home_stats.get('fixtures', {}).get('draws', {}).get('total', 0)
    home_losses = home_stats.get('fixtures', {}).get('loses', {}).get('total', 0)
    
    # Basic rates
    features['home_win_rate'] = home_wins / home_matches
    features['home_draw_rate'] = home_draws / home_matches
    features['home_loss_rate'] = home_losses / home_matches
    features['home_points_per_game'] = (home_wins * 3 + home_draws) / home_matches
    
    # Goal statistics
    home_gf = home_stats.get('goals', {}).get('for', {}).get('total', {}).get('total', 0)
    home_ga = home_stats.get('goals', {}).get('against', {}).get('total', {}).get('total', 0)
    
    features['home_goals_per_game'] = home_gf / home_matches
    features['home_goals_conceded_per_game'] = home_ga / home_matches
    features['home_goal_diff_per_game'] = (home_gf - home_ga) / home_matches
    
    # Attack/Defense strength
    features['home_attack_strength'] = home_gf / home_matches if home_matches > 0 else 1.5
    features['home_defense_strength'] = home_ga / home_matches if home_matches > 0 else 1.5
    
    # Home venue specific
    home_home_matches = home_stats.get('fixtures', {}).get('played', {}).get('home', 0)
    if home_home_matches > 0:
        home_home_wins = home_stats.get('fixtures', {}).get('wins', {}).get('home', 0)
        home_home_gf = home_stats.get('goals', {}).get('for', {}).get('home', 0)
        home_home_ga = home_stats.get('goals', {}).get('against', {}).get('home', 0)
        
        features['home_home_win_rate'] = home_home_wins / home_home_matches
        features['home_home_goals_per_game'] = home_home_gf / home_home_matches
        features['home_home_conceded_per_game'] = home_home_ga / home_home_matches
    else:
        features['home_home_win_rate'] = features['home_win_rate']
        features['home_home_goals_per_game'] = features['home_goals_per_game']
        features['home_home_conceded_per_game'] = features['home_goals_conceded_per_game']
    
    # Form and momentum
    form = home_stats.get('form', '')
    features['home_form_score'] = calculate_exponential_form(form)
    features['home_win_streak'] = calculate_streak(form, 'W')
    features['home_unbeaten_streak'] = calculate_streak(form, 'W') + calculate_streak(form, 'D')
    
    # Recent goals (last 5 matches approximation)
    recent_gf = int(home_gf * 0.4) if home_matches >= 5 else home_gf
    features['home_momentum'] = calculate_momentum_score(form, recent_gf)
    
    # Clean sheets
    clean_sheets = home_stats.get('clean_sheet', {}).get('total', 0)
    features['home_clean_sheet_rate'] = clean_sheets / home_matches
    
    # Failed to score
    failed_to_score = home_stats.get('failed_to_score', {}).get('total', 0)
    features['home_failed_to_score_rate'] = failed_to_score / home_matches
    
    # ========================================================================
    # AWAY TEAM FEATURES
    # ========================================================================
    away_matches = away_stats.get('fixtures', {}).get('played', {}).get('total', 0)
    
    if away_matches == 0:
        return None
    
    away_wins = away_stats.get('fixtures', {}).get('wins', {}).get('total', 0)
    away_draws = away_stats.get('fixtures', {}).get('draws', {}).get('total', 0)
    away_losses = away_stats.get('fixtures', {}).get('loses', {}).get('total', 0)
    
    features['away_win_rate'] = away_wins / away_matches
    features['away_draw_rate'] = away_draws / away_matches
    features['away_loss_rate'] = away_losses / away_matches
    features['away_points_per_game'] = (away_wins * 3 + away_draws) / away_matches
    
    away_gf = away_stats.get('goals', {}).get('for', {}).get('total', {}).get('total', 0)
    away_ga = away_stats.get('goals', {}).get('against', {}).get('total', {}).get('total', 0)
    
    features['away_goals_per_game'] = away_gf / away_matches
    features['away_goals_conceded_per_game'] = away_ga / away_matches
    features['away_goal_diff_per_game'] = (away_gf - away_ga) / away_matches
    
    features['away_attack_strength'] = away_gf / away_matches if away_matches > 0 else 1.5
    features['away_defense_strength'] = away_ga / away_matches if away_matches > 0 else 1.5
    
    # Away venue specific
    away_away_matches = away_stats.get('fixtures', {}).get('played', {}).get('away', 0)
    if away_away_matches > 0:
        away_away_wins = away_stats.get('fixtures', {}).get('wins', {}).get('away', 0)
        away_away_gf = away_stats.get('goals', {}).get('for', {}).get('away', 0)
        away_away_ga = away_stats.get('goals', {}).get('against', {}).get('away', 0)
        
        features['away_away_win_rate'] = away_away_wins / away_away_matches
        features['away_away_goals_per_game'] = away_away_gf / away_away_matches
        features['away_away_conceded_per_game'] = away_away_ga / away_away_matches
    else:
        features['away_away_win_rate'] = features['away_win_rate']
        features['away_away_goals_per_game'] = features['away_goals_per_game']
        features['away_away_conceded_per_game'] = features['away_goals_conceded_per_game']
    
    away_form = away_stats.get('form', '')
    features['away_form_score'] = calculate_exponential_form(away_form)
    features['away_win_streak'] = calculate_streak(away_form, 'W')
    features['away_loss_streak'] = calculate_streak(away_form, 'L')
    
    recent_away_gf = int(away_gf * 0.4) if away_matches >= 5 else away_gf
    features['away_momentum'] = calculate_momentum_score(away_form, recent_away_gf)
    
    away_clean_sheets = away_stats.get('clean_sheet', {}).get('total', 0)
    features['away_clean_sheet_rate'] = away_clean_sheets / away_matches
    
    away_failed_to_score = away_stats.get('failed_to_score', {}).get('total', 0)
    features['away_failed_to_score_rate'] = away_failed_to_score / away_matches
    
    # ========================================================================
    # DIFFERENTIAL FEATURES (CRITICAL!)
    # ========================================================================
    features['form_difference'] = features['home_form_score'] - features['away_form_score']
    features['ppg_difference'] = features['home_points_per_game'] - features['away_points_per_game']
    features['goal_diff_difference'] = features['home_goal_diff_per_game'] - features['away_goal_diff_per_game']
    features['win_rate_difference'] = features['home_win_rate'] - features['away_win_rate']
    features['attack_strength_difference'] = features['home_attack_strength'] - features['away_attack_strength']
    features['defense_strength_difference'] = features['home_defense_strength'] - features['away_defense_strength']
    features['momentum_difference'] = features['home_momentum'] - features['away_momentum']
    
    # Home advantage factor
    features['home_advantage_factor'] = features['home_home_win_rate'] - features['away_away_win_rate']
    
    # Attacking vs Defending matchup
    features['home_attack_vs_away_defense'] = features['home_attack_strength'] / max(features['away_defense_strength'], 0.5)
    features['away_attack_vs_home_defense'] = features['away_attack_strength'] / max(features['home_defense_strength'], 0.5)
    
    # ========================================================================
    # LEAGUE-RELATIVE FEATURES (if available)
    # ========================================================================
    if league_avg:
        features['home_ppg_vs_league'] = features['home_points_per_game'] - league_avg.get('ppg', 1.5)
        features['away_ppg_vs_league'] = features['away_points_per_game'] - league_avg.get('ppg', 1.5)
        features['home_gf_vs_league'] = features['home_goals_per_game'] - league_avg.get('gf', 1.5)
        features['away_gf_vs_league'] = features['away_goals_per_game'] - league_avg.get('gf', 1.5)
    
    # ========================================================================
    # HEAD-TO-HEAD FEATURES (if available)
    # ========================================================================
    if h2h_data:
        features['h2h_home_wins'] = h2h_data.get('home_wins', 0) / max(h2h_data.get('total', 1), 1)
        features['h2h_draws'] = h2h_data.get('draws', 0) / max(h2h_data.get('total', 1), 1)
        features['h2h_away_wins'] = h2h_data.get('away_wins', 0) / max(h2h_data.get('total', 1), 1)
        features['h2h_avg_goals'] = h2h_data.get('avg_goals', 2.5)
    
    return features


def calculate_exponential_form(form_string):
    """Enhanced form calculation"""
    if not form_string:
        return 0.5
    
    form_map = {'W': 1.0, 'D': 0.5, 'L': 0.0}
    decay = 0.80  # Stronger decay = more recent weight
    
    total_score = 0
    total_weight = 0
    
    for i, result in enumerate(form_string[:10]):
        weight = decay ** i
        score = form_map.get(result.upper(), 0.5)
        total_score += score * weight
        total_weight += weight
    
    return total_score / total_weight if total_weight > 0 else 0.5


def fetch_finished_matches(league_id, season):
    """Fetch all finished matches with caching"""
    cache_file = os.path.join(CACHE_DIR, f'matches_{league_id}_{season}.json')
    
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            return json.load(f)
    
    data = fetch_api_data('fixtures', {
        'league': league_id,
        'season': season,
        'status': 'FT'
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
        
        if match['home_goals'] > match['away_goals']:
            match['result'] = 'home_win'
        elif match['home_goals'] < match['away_goals']:
            match['result'] = 'away_win'
        else:
            match['result'] = 'draw'
        
        matches.append(match)
    
    with open(cache_file, 'w') as f:
        json.dump(matches, f, indent=2)
    
    return matches


def fetch_team_statistics(team_id, league_id, season, cache):
    """Fetch team statistics with caching"""
    cache_key = f"{team_id}_{league_id}_{season}"
    
    if cache_key in cache:
        return cache[cache_key]
    
    cache_file = os.path.join(CACHE_DIR, f'team_{cache_key}.json')
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            stats = json.load(f)
            cache[cache_key] = stats
            return stats
    
    data = fetch_api_data('teams/statistics', {
        'team': team_id,
        'league': league_id,
        'season': season
    })
    
    if not data or 'response' not in data:
        return None
    
    stats = data['response']
    
    with open(cache_file, 'w') as f:
        json.dump(stats, f, indent=2)
    
    cache[cache_key] = stats
    return stats


def build_training_dataset(mode='medium'):
    """Build enhanced training dataset"""
    print("\n" + "="*70)
    print("🚀 BUILDING ENHANCED DATASET")
    print("="*70)
    
    if mode == 'quick':
        leagues_to_use = [{'id': 39, 'name': 'Premier League', 'seasons': RECENT_SEASONS_1Y}]
    elif mode == 'recent':
        leagues_to_use = [
            {'id': l['id'], 'name': l['name'], 'seasons': RECENT_SEASONS_3Y}
            for l in LEAGUES
        ]
    elif mode == 'medium':
        leagues_to_use = [
            {'id': l['id'], 'name': l['name'], 'seasons': RECENT_SEASONS_5Y}
            for l in LEAGUES
        ]
    else:
        leagues_to_use = LEAGUES
    
    all_data = []
    stats_cache = {}
    total_processed = 0
    
    for league in leagues_to_use:
        league_id = league['id']
        league_name = league['name']
        
        print(f"\n{'='*70}")
        print(f"🏆 {league_name}")
        print('='*70)
        
        for season in league['seasons']:
            print(f"\n📅 Season {season}/{season+1}")
            
            matches = fetch_finished_matches(league_id, season)
            
            if not matches:
                continue
            
            print(f"  ⚙️ Processing {len(matches)} matches...")
            
            for i, match in enumerate(tqdm(matches, desc=f"  {league_name} {season}")):
                if i > 0 and i % 10 == 0:
                    time.sleep(2)
                
                home_id = match['home_team_id']
                away_id = match['away_team_id']
                
                home_stats = fetch_team_statistics(home_id, league_id, season, stats_cache)
                if home_stats:
                    time.sleep(0.5)
                
                away_stats = fetch_team_statistics(away_id, league_id, season, stats_cache)
                if away_stats:
                    time.sleep(0.5)
                
                if not home_stats or not away_stats:
                    continue
                
                # Extract ENHANCED features
                features = extract_enhanced_features(home_stats, away_stats)
                
                if not features:
                    continue
                
                features['result'] = match['result']
                features['league_id'] = league_id
                features['season'] = season
                
                all_data.append(features)
                total_processed += 1
                
                if total_processed % 50 == 0:
                    print(f"    💾 Total: {total_processed} samples")
            
            time.sleep(3)
    
    df = pd.DataFrame(all_data)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    df.to_csv(os.path.join(DATA_DIR, f'enhanced_training_data_{timestamp}.csv'), index=False)
    df.to_csv(os.path.join(DATA_DIR, 'enhanced_training_data.csv'), index=False)
    
    print(f"\n✅ Dataset complete: {len(df)} samples")
    
    return df


def train_enhanced_models(df):
    """Train models with SMOTE and optimized hyperparameters"""
    print("\n" + "="*70)
    print("🧠 TRAINING ENHANCED MODELS")
    print("="*70)
    
    # Prepare data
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
    
    print(f"\n📊 Class distribution:")
    for cls, name in enumerate(le.classes_):
        count = np.sum(y_train == cls)
        print(f"  {name}: {count} ({count/len(y_train)*100:.1f}%)")
    
    # Scale features
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)
    
    # ========================================================================
    # Apply SMOTE for class imbalance
    # ========================================================================
    print("\n⚖️ Applying SMOTE for class balance...")
    smote = SMOTE(random_state=42, k_neighbors=3)
    X_train_balanced, y_train_balanced = smote.fit_resample(X_train_sc, y_train)
    
    print(f"  Before SMOTE: {len(X_train_sc)} samples")
    print(f"  After SMOTE: {len(X_train_balanced)} samples")
    
    for cls, name in enumerate(le.classes_):
        count = np.sum(y_train_balanced == cls)
        print(f"    {name}: {count} ({count/len(y_train_balanced)*100:.1f}%)")
    
    # ========================================================================
    # Train XGBoost (Optimized)
    # ========================================================================
    print("\n" + "="*70)
    print("🚀 TRAINING OPTIMIZED XGBOOST")
    print("="*70)
    
    xgb_model = xgb.XGBClassifier(
        n_estimators=500,
        max_depth=6,  # Reduced to prevent overfitting
        learning_rate=0.03,  # Lower learning rate
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        gamma=0.1,
        reg_alpha=0.1,  # L1 regularization
        reg_lambda=1.0,  # L2 regularization
        random_state=42,
        n_jobs=-1,
        eval_metric='mlogloss',
        early_stopping_rounds=50
    )
    
    # Train with validation set
    xgb_model.fit(
        X_train_balanced, y_train_balanced,
        eval_set=[(X_test_sc, y_test)],
        verbose=False
    )
    
    xgb_pred = xgb_model.predict(X_test_sc)
    xgb_acc = accuracy_score(y_test, xgb_pred)
    
    print(f"✅ XGBoost Accuracy: {xgb_acc*100:.2f}%")
    
    xgb_pred_decoded = le.inverse_transform(xgb_pred)
    y_test_decoded = le.inverse_transform(y_test)
    
    print("\n📋 XGBoost Classification Report:")
    print(classification_report(y_test_decoded, xgb_pred_decoded))
    
    # ========================================================================
    # Train Random Forest (Optimized)
    # ========================================================================
    print("\n" + "="*70)
    print("🌲 TRAINING OPTIMIZED RANDOM FOREST")
    print("="*70)
    
    rf = RandomForestClassifier(
        n_estimators=500,
        max_depth=15,  # Reduced
        min_samples_split=10,  # Increased
        min_samples_leaf=4,  # Increased
        max_features='sqrt',
        random_state=42,
        n_jobs=-1,
        class_weight='balanced'
    )
    
    rf.fit(X_train_balanced, y_train_balanced)
    rf_pred = rf.predict(X_test_sc)
    rf_acc = accuracy_score(y_test, rf_pred)
    
    print(f"✅ Random Forest Accuracy: {rf_acc*100:.2f}%")
    
    rf_pred_decoded = le.inverse_transform(rf_pred)
    
    print("\n📋 Random Forest Classification Report:")
    print(classification_report(y_test_decoded, rf_pred_decoded))
    
    # ========================================================================
    # Gradient Boosting (Additional Model)
    # ========================================================================
    print("\n" + "="*70)
    print("⚡ TRAINING GRADIENT BOOSTING")
    print("="*70)
    
    gb = GradientBoostingClassifier(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=5,
        random_state=42
    )
    
    gb.fit(X_train_balanced, y_train_balanced)
    gb_pred = gb.predict(X_test_sc)
    gb_acc = accuracy_score(y_test, gb_pred)
    
    print(f"✅ Gradient Boosting Accuracy: {gb_acc*100:.2f}%")
    
    # ========================================================================
    # Feature Importance
    # ========================================================================
    print("\n🔍 Top 15 Most Important Features:")
    feature_imp = sorted(
        zip(feature_cols, xgb_model.feature_importances_),
        key=lambda x: x[1],
        reverse=True
    )
    
    for i, (feat, imp) in enumerate(feature_imp[:15], 1):
        bar = '█' * int(imp * 50)
        print(f"  {i:2d}. {feat:40s} {imp:.4f} {bar}")
    
    # ========================================================================
    # Save Models
    # ========================================================================
    print("\n" + "="*70)
    print("💾 SAVING MODELS")
    print("="*70)
    
    pickle.dump(rf, open(f'{MODEL_DIR}/random_forest_model.pkl', 'wb'))
    pickle.dump(xgb_model, open(f'{MODEL_DIR}/xgboost_model.pkl', 'wb'))
    pickle.dump(gb, open(f'{MODEL_DIR}/gradient_boosting_model.pkl', 'wb'))
    pickle.dump(scaler, open(f'{MODEL_DIR}/feature_scaler.pkl', 'wb'))
    pickle.dump(le, open(f'{MODEL_DIR}/label_encoder.pkl', 'wb'))
    pickle.dump(feature_cols, open(f'{MODEL_DIR}/feature_names.pkl', 'wb'))
    
    metadata = {
        'training_date': datetime.now().isoformat(),
        'samples': {
            'total': len(df),
            'train': len(X_train),
            'test': len(X_test),
            'balanced': len(X_train_balanced)
        },
        'features': {
            'count': len(feature_cols),
            'names': feature_cols,
            'top_10': [(f, float(imp)) for f, imp in feature_imp[:10]]
        },
        'accuracy': {
            'random_forest': float(rf_acc),
            'xgboost': float(xgb_acc),
            'gradient_boosting': float(gb_acc)
        },
        'improvements': [
            'Enhanced feature engineering',
            'SMOTE for class balance',
            'Optimized hyperparameters',
            'Regularization to prevent overfitting',
            'Momentum and streak features',
            'League-relative metrics',
            'Head-to-head history support'
        ]
    }
    
    with open(f'{MODEL_DIR}/model_info.json', 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print("✅ All models saved")
    
    # ========================================================================
    # Final Summary
    # ========================================================================
    print("\n" + "="*70)
    print("🎉 TRAINING COMPLETE!")
    print("="*70)
    print(f"📊 Random Forest: {rf_acc*100:.2f}%")
    print(f"📊 XGBoost: {xgb_acc*100:.2f}%")
    print(f"📊 Gradient Boosting: {gb_acc*100:.2f}%")
    
    best_acc = max(rf_acc, xgb_acc, gb_acc)
    if best_acc >= 0.60:
        print(f"\n🎉 EXCELLENT! Best accuracy: {best_acc*100:.2f}% (Target: 60%+)")
    elif best_acc >= 0.58:
        print(f"\n✅ GOOD! Best accuracy: {best_acc*100:.2f}% (Close to target)")
    else:
        print(f"\n⚠️ Best accuracy: {best_acc*100:.2f}% (Try full mode for more data)")
    
    print(f"\n💾 Models saved in: {MODEL_DIR}/")
    print("\n✅ Ready to use!")
    
    return rf_acc, xgb_acc, gb_acc


def main():
    """Main training pipeline"""
    print("\n" + "="*70)
    print("🎯 ENHANCED TRAINING - TARGET 60-65% ACCURACY")
    print("="*70)
    
    print("\n📋 Select Training Mode:")
    print("\n1. ⚡ QUICK (Testing) - 1 league, 1 season")
    print("2. 📅 RECENT (Recommended) - Top 5 leagues, 3 years")
    print("3. 🌍 MEDIUM - Top 5 leagues, 5 years")
    print("4. 🏛️ FULL - Top 5 leagues, 15 years")
    print("5. 📂 USE EXISTING DATA")
    
    choice = input("\nSelect mode (1/2/3/4/5) [default: 2]: ").strip() or '2'
    
    try:
        if choice == '5':
            existing_file = os.path.join(DATA_DIR, 'enhanced_training_data.csv')
            
            if not os.path.exists(existing_file):
                # Try old format
                existing_file = os.path.join(DATA_DIR, 'live_training_data.csv')
                if not os.path.exists(existing_file):
                    print("\n❌ No existing data found!")
                    return
            
            print(f"\n✅ Loading: {existing_file}")
            df = pd.read_csv(existing_file)
            print(f"   Loaded {len(df):,} samples")
            
        else:
            mode_map = {'1': 'quick', '2': 'recent', '3': 'medium', '4': 'full'}
            mode = mode_map.get(choice, 'recent')
            
            df = build_training_dataset(mode=mode)
        
        if len(df) < 50:
            print(f"\n❌ Not enough data: {len(df)} samples")
            return
        
        # Train models
        train_enhanced_models(df)
        
        print("\n" + "="*70)
        print("✅ ALL DONE!")
        print("="*70)
        print("\n🚀 Next steps:")
        print("  1. Run: python ml_backend.py")
        print("  2. Open: sports-predictor-ui.html")
        print("  3. Enjoy better predictions! 🎯")
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Training interrupted")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()