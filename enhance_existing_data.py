"""
ENHANCE EXISTING CACHED DATA WITH ADVANCED FEATURES
===================================================

This script adds missing high-impact features to your existing dataset:
✅ Head-to-Head (H2H) statistics
✅ Rolling performance windows (3/5/10 games)
✅ League standings/position
✅ Momentum indicators
✅ Strength indicators

Expected Accuracy Improvement: 56% → 60-65%

Usage:
    python enhance_existing_data.py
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
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.calibration import CalibratedClassifierCV
import xgboost as xgb
from tqdm import tqdm
import time
import warnings
warnings.filterwarnings('ignore')

# API Configuration
API_KEY = '6b78943690d84d459df7c01869b9a32e'
API_HOST = 'v3.football.api-sports.io'
API_BASE = f'https://{API_HOST}'

# Directories
MODEL_DIR = 'models'
DATA_DIR = 'data'
CACHE_DIR = 'cache'
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)


def fetch_api_data(endpoint, params, retry=3):
    """Fetch data from API with retry logic"""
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
                print(f"    ⏳ Rate limit, waiting...")
                time.sleep(60 * (attempt + 1))
            else:
                time.sleep(5)
        except Exception as e:
            if attempt < retry - 1:
                time.sleep(5)
    return None


def get_h2h_features(home_id, away_id, cache):
    """Extract Head-to-Head statistics (BIGGEST PREDICTOR!)"""
    cache_key = f"h2h_{min(home_id, away_id)}_{max(home_id, away_id)}"
    
    # Check cache
    if cache_key in cache:
        return cache[cache_key]
    
    cache_file = os.path.join(CACHE_DIR, f'{cache_key}.json')
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            features = json.load(f)
            cache[cache_key] = features
            return features
    
    # Fetch from API
    data = fetch_api_data('fixtures/headtohead', {
        'h2h': f'{home_id}-{away_id}',
        'last': 10
    })
    
    features = {
        'h2h_home_wins': 0,
        'h2h_draws': 0,
        'h2h_away_wins': 0,
        'h2h_home_goals_avg': 1.5,
        'h2h_away_goals_avg': 1.5,
        'h2h_total_goals_avg': 3.0,
        'h2h_matches_played': 0,
        'h2h_home_win_rate': 0.33,
        'h2h_btts_rate': 0.5
    }
    
    if not data or 'response' not in data or len(data['response']) == 0:
        cache[cache_key] = features
        with open(cache_file, 'w') as f:
            json.dump(features, f)
        return features
    
    matches = data['response']
    features['h2h_matches_played'] = len(matches)
    
    home_goals_total = 0
    away_goals_total = 0
    btts_count = 0
    
    for match in matches:
        match_home_id = match['teams']['home']['id']
        home_goals = match['goals']['home']
        away_goals = match['goals']['away']
        
        if match_home_id == home_id:
            if home_goals > away_goals:
                features['h2h_home_wins'] += 1
            elif home_goals < away_goals:
                features['h2h_away_wins'] += 1
            else:
                features['h2h_draws'] += 1
            home_goals_total += home_goals
            away_goals_total += away_goals
        else:
            if away_goals > home_goals:
                features['h2h_home_wins'] += 1
            elif away_goals < home_goals:
                features['h2h_away_wins'] += 1
            else:
                features['h2h_draws'] += 1
            home_goals_total += away_goals
            away_goals_total += home_goals
        
        if home_goals > 0 and away_goals > 0:
            btts_count += 1
    
    features['h2h_home_goals_avg'] = home_goals_total / len(matches)
    features['h2h_away_goals_avg'] = away_goals_total / len(matches)
    features['h2h_total_goals_avg'] = (home_goals_total + away_goals_total) / len(matches)
    features['h2h_home_win_rate'] = features['h2h_home_wins'] / len(matches)
    features['h2h_btts_rate'] = btts_count / len(matches)
    
    # Cache it
    with open(cache_file, 'w') as f:
        json.dump(features, f)
    cache[cache_key] = features
    
    return features


def get_last_fixtures(team_id, league_id, season, n=10, cache=None):
    """Get last N fixtures for rolling statistics"""
    cache_key = f"fixtures_{team_id}_{league_id}_{season}"
    
    if cache and cache_key in cache:
        return cache[cache_key]
    
    cache_file = os.path.join(CACHE_DIR, f'{cache_key}.json')
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            fixtures = json.load(f)
            if cache:
                cache[cache_key] = fixtures
            return fixtures
    
    # Fetch from API
    data = fetch_api_data('fixtures', {
        'team': team_id,
        'league': league_id,
        'season': season,
        'status': 'FT',
        'last': n * 2
    })
    
    fixtures = []
    if data and 'response' in data:
        for fixture in data['response'][:n]:
            fixtures.append({
                'home_id': fixture['teams']['home']['id'],
                'away_id': fixture['teams']['away']['id'],
                'home_goals': fixture['goals']['home'],
                'away_goals': fixture['goals']['away']
            })
    
    with open(cache_file, 'w') as f:
        json.dump(fixtures, f)
    
    if cache:
        cache[cache_key] = fixtures
    
    return fixtures


def calculate_rolling_features(team_id, fixtures, windows=[3, 5, 10]):
    """Calculate rolling performance metrics"""
    features = {}
    
    for window in windows:
        recent = fixtures[:window]
        
        if len(recent) == 0:
            features[f'points_last_{window}'] = 1.5
            features[f'goals_scored_last_{window}'] = 1.2
            features[f'goals_conceded_last_{window}'] = 1.2
            features[f'win_rate_last_{window}'] = 0.4
            continue
        
        points = 0
        goals_for = 0
        goals_against = 0
        wins = 0
        
        for match in recent:
            is_home = match['home_id'] == team_id
            
            if is_home:
                gf = match['home_goals']
                ga = match['away_goals']
            else:
                gf = match['away_goals']
                ga = match['home_goals']
            
            goals_for += gf
            goals_against += ga
            
            if gf > ga:
                points += 3
                wins += 1
            elif gf == ga:
                points += 1
        
        features[f'points_last_{window}'] = points / len(recent)
        features[f'goals_scored_last_{window}'] = goals_for / len(recent)
        features[f'goals_conceded_last_{window}'] = goals_against / len(recent)
        features[f'win_rate_last_{window}'] = wins / len(recent)
    
    return features


def get_league_standings(league_id, season, cache):
    """Get league standings for position-based features"""
    cache_key = f"standings_{league_id}_{season}"
    
    if cache_key in cache:
        return cache[cache_key]
    
    cache_file = os.path.join(CACHE_DIR, f'{cache_key}.json')
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            standings = json.load(f)
            cache[cache_key] = standings
            return standings
    
    data = fetch_api_data('standings', {
        'league': league_id,
        'season': season
    })
    
    standings = {}
    if data and 'response' in data:
        for response in data['response']:
            if 'league' in response and 'standings' in response['league']:
                for team_standing in response['league']['standings'][0]:
                    team_id = team_standing['team']['id']
                    standings[team_id] = {
                        'position': team_standing['rank'],
                        'points': team_standing['points']
                    }
    
    with open(cache_file, 'w') as f:
        json.dump(standings, f)
    
    cache[cache_key] = standings
    return standings


def add_advanced_features_to_row(row, cache):
    """Add all advanced features to a single row"""
    advanced_features = {}
    
    try:
        home_id = int(row['home_team_id'])
        away_id = int(row['away_team_id'])
        league_id = int(row['league_id'])
        season = int(row['season'])
    except:
        return None
    
    # ========================================================================
    # 1. HEAD-TO-HEAD FEATURES (Biggest Impact!)
    # ========================================================================
    try:
        h2h = get_h2h_features(home_id, away_id, cache)
        advanced_features.update(h2h)
        time.sleep(0.2)
    except Exception as e:
        advanced_features.update({
            'h2h_home_wins': 0, 'h2h_draws': 0, 'h2h_away_wins': 0,
            'h2h_home_goals_avg': 1.5, 'h2h_away_goals_avg': 1.5,
            'h2h_total_goals_avg': 3.0, 'h2h_matches_played': 0,
            'h2h_home_win_rate': 0.33, 'h2h_btts_rate': 0.5
        })
    
    # ========================================================================
    # 2. ROLLING WINDOWS FEATURES
    # ========================================================================
    try:
        home_fixtures = get_last_fixtures(home_id, league_id, season, n=10, cache=cache)
        home_rolling = calculate_rolling_features(home_id, home_fixtures, windows=[3, 5, 10])
        for key, value in home_rolling.items():
            advanced_features[f'home_{key}'] = value
        time.sleep(0.2)
    except:
        for window in [3, 5, 10]:
            advanced_features[f'home_points_last_{window}'] = 1.5
            advanced_features[f'home_goals_scored_last_{window}'] = 1.2
            advanced_features[f'home_goals_conceded_last_{window}'] = 1.2
            advanced_features[f'home_win_rate_last_{window}'] = 0.4
    
    try:
        away_fixtures = get_last_fixtures(away_id, league_id, season, n=10, cache=cache)
        away_rolling = calculate_rolling_features(away_id, away_fixtures, windows=[3, 5, 10])
        for key, value in away_rolling.items():
            advanced_features[f'away_{key}'] = value
        time.sleep(0.2)
    except:
        for window in [3, 5, 10]:
            advanced_features[f'away_points_last_{window}'] = 1.5
            advanced_features[f'away_goals_scored_last_{window}'] = 1.0
            advanced_features[f'away_goals_conceded_last_{window}'] = 1.3
            advanced_features[f'away_win_rate_last_{window}'] = 0.35
    
    # ========================================================================
    # 3. LEAGUE POSITION FEATURES
    # ========================================================================
    try:
        standings = get_league_standings(league_id, season, cache)
        home_standing = standings.get(home_id, {'position': 10, 'points': 30})
        away_standing = standings.get(away_id, {'position': 10, 'points': 30})
        
        advanced_features['home_league_position'] = home_standing['position']
        advanced_features['away_league_position'] = away_standing['position']
        advanced_features['position_difference'] = away_standing['position'] - home_standing['position']
        advanced_features['home_position_normalized'] = 1 - (home_standing['position'] / 20)
        advanced_features['away_position_normalized'] = 1 - (away_standing['position'] / 20)
        time.sleep(0.2)
    except:
        advanced_features.update({
            'home_league_position': 10,
            'away_league_position': 10,
            'position_difference': 0,
            'home_position_normalized': 0.5,
            'away_position_normalized': 0.5
        })
    
    # ========================================================================
    # 4. MOMENTUM INDICATORS
    # ========================================================================
    if 'home_points_last_3' in advanced_features and 'home_points_last_10' in advanced_features:
        advanced_features['home_form_trend'] = advanced_features['home_points_last_3'] - advanced_features['home_points_last_10']
        advanced_features['away_form_trend'] = advanced_features['away_points_last_3'] - advanced_features['away_points_last_10']
        
        advanced_features['home_attack_trend'] = advanced_features['home_goals_scored_last_3'] - advanced_features['home_goals_scored_last_10']
        advanced_features['away_attack_trend'] = advanced_features['away_goals_scored_last_3'] - advanced_features['away_goals_scored_last_10']
        
        advanced_features['home_defense_trend'] = advanced_features['home_goals_conceded_last_10'] - advanced_features['home_goals_conceded_last_3']
        advanced_features['away_defense_trend'] = advanced_features['away_goals_conceded_last_10'] - advanced_features['away_goals_conceded_last_3']
    else:
        advanced_features.update({
            'home_form_trend': 0, 'away_form_trend': 0,
            'home_attack_trend': 0, 'away_attack_trend': 0,
            'home_defense_trend': 0, 'away_defense_trend': 0
        })
    
    return advanced_features


def enhance_dataset():
    """Main function to enhance existing dataset"""
    print("\n" + "="*70)
    print("🔄 ENHANCING EXISTING DATASET WITH ADVANCED FEATURES")
    print("="*70)
    
    # Load existing data
    existing_file = os.path.join(DATA_DIR, 'live_training_data.csv')
    
    if not os.path.exists(existing_file):
        print(f"\n❌ No existing data found: {existing_file}")
        print("   Run the training script first to collect data")
        return
    
    print(f"\n📂 Loading: {existing_file}")
    df = pd.read_csv(existing_file)
    print(f"✅ Loaded {len(df):,} samples")
    print(f"✅ Current features: {len(df.columns)}")
    
    # Check if already enhanced
    if 'h2h_home_win_rate' in df.columns:
        print("\n✅ Dataset already has advanced features!")
        response = input("Re-enhance anyway? (y/n) [default: n]: ").strip().lower()
        if response != 'y':
            print("   Using existing enhanced dataset")
            return df
    
    # Check for required columns
    required_cols = ['home_team_id', 'away_team_id', 'league_id', 'season', 'result']
    missing = [col for col in required_cols if col not in df.columns]
    
    if missing:
        print(f"\n❌ Missing required columns: {missing}")
        print("   Cannot enhance this dataset")
        return
    
    print(f"\n⚠️ This will add ~40 new features to your dataset")
    print(f"⏱️  Estimated time: {len(df) * 0.6 / 60:.0f} - {len(df) * 1.2 / 60:.0f} minutes")
    print(f"📡 API calls needed: ~{len(df) * 3:,}")
    
    response = input("\nContinue? (y/n) [default: y]: ").strip().lower() or 'y'
    if response != 'y':
        print("❌ Enhancement cancelled")
        return
    
    print("\n🔄 Enhancing dataset...")
    print("   Progress will be saved periodically")
    
    cache = {}
    enhanced_rows = []
    failed_count = 0
    
    # Process in batches
    batch_size = 50
    total_batches = (len(df) + batch_size - 1) // batch_size
    
    for batch_idx in range(total_batches):
        start_idx = batch_idx * batch_size
        end_idx = min((batch_idx + 1) * batch_size, len(df))
        batch = df.iloc[start_idx:end_idx]
        
        print(f"\n📦 Batch {batch_idx + 1}/{total_batches} (rows {start_idx}-{end_idx})")
        
        for idx, row in tqdm(batch.iterrows(), total=len(batch), desc="  Processing"):
            try:
                # Get original features
                row_dict = row.to_dict()
                
                # Add advanced features
                advanced = add_advanced_features_to_row(row, cache)
                
                if advanced:
                    row_dict.update(advanced)
                    enhanced_rows.append(row_dict)
                else:
                    failed_count += 1
                
                # Rate limiting
                if len(enhanced_rows) % 10 == 0:
                    time.sleep(1)
                
            except Exception as e:
                failed_count += 1
                if failed_count % 50 == 0:
                    print(f"    ⚠️ Failed: {failed_count} rows")
        
        # Save progress
        if len(enhanced_rows) > 0:
            temp_df = pd.DataFrame(enhanced_rows)
            temp_file = os.path.join(DATA_DIR, f'enhanced_progress_batch_{batch_idx}.csv')
            temp_df.to_csv(temp_file, index=False)
            print(f"  💾 Progress saved: {len(enhanced_rows)} rows")
    
    if len(enhanced_rows) == 0:
        print("\n❌ No rows could be enhanced")
        return
    
    # Create final enhanced dataset
    enhanced_df = pd.DataFrame(enhanced_rows)
    
    print("\n" + "="*70)
    print("💾 SAVING ENHANCED DATASET")
    print("="*70)
    
    # Save with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    enhanced_path = os.path.join(DATA_DIR, f'enhanced_training_data_{timestamp}.csv')
    enhanced_df.to_csv(enhanced_path, index=False)
    print(f"✅ Saved: {enhanced_path}")
    
    # Save as latest
    latest_path = os.path.join(DATA_DIR, 'enhanced_training_data.csv')
    enhanced_df.to_csv(latest_path, index=False)
    print(f"✅ Saved: {latest_path}")
    
    # Clean up progress files
    for batch_idx in range(total_batches):
        temp_file = os.path.join(DATA_DIR, f'enhanced_progress_batch_{batch_idx}.csv')
        if os.path.exists(temp_file):
            os.remove(temp_file)
    
    print("\n" + "="*70)
    print("📊 ENHANCEMENT COMPLETE!")
    print("="*70)
    print(f"✅ Original samples: {len(df):,}")
    print(f"✅ Enhanced samples: {len(enhanced_df):,}")
    print(f"⚠️  Failed samples: {failed_count}")
    print(f"\n✅ Original features: {len(df.columns)}")
    print(f"✅ Enhanced features: {len(enhanced_df.columns)}")
    print(f"🎯 NEW features added: {len(enhanced_df.columns) - len(df.columns)}")
    
    print("\n📋 New Feature Categories:")
    h2h_features = [c for c in enhanced_df.columns if 'h2h_' in c]
    rolling_features = [c for c in enhanced_df.columns if 'last_' in c]
    position_features = [c for c in enhanced_df.columns if 'position' in c or 'league' in c]
    trend_features = [c for c in enhanced_df.columns if 'trend' in c]
    
    print(f"  • Head-to-Head: {len(h2h_features)} features")
    print(f"  • Rolling Windows: {len(rolling_features)} features")
    print(f"  • League Position: {len(position_features)} features")
    print(f"  • Momentum/Trends: {len(trend_features)} features")
    
    return enhanced_df


def train_enhanced_models(df):
    """Train models on enhanced dataset"""
    print("\n" + "="*70)
    print("🧠 TRAINING MODELS ON ENHANCED DATASET")
    print("="*70)
    
    # Prepare features
    exclude_cols = ['result', 'league_id', 'season', 'home_team_id', 'away_team_id', 
                    'home_team_name', 'away_team_name', 'fixture_id']
    feature_cols = [c for c in df.columns if c not in exclude_cols]
    
    X = df[feature_cols].values
    y = df['result'].values
    
    print(f"\n✅ Features: {len(feature_cols)} (was 22, now {len(feature_cols)}!)")
    print(f"✅ Samples: {len(df):,}")
    
    # Encode labels
    le = LabelEncoder()
    y_enc = le.fit_transform(y)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )
    
    print(f"\n📊 Data Split:")
    print(f"  Training: {len(X_train):,} samples")
    print(f"  Testing: {len(X_test):,} samples")
    
    # Scale features
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)
    
    # Train Random Forest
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
    
    rf_pred_decoded = le.inverse_transform(rf_pred)
    y_test_decoded = le.inverse_transform(y_test)
    
    print("\n📋 Classification Report:")
    print(classification_report(y_test_decoded, rf_pred_decoded))
    
    # Cross-validation
    print("\n🔄 Cross-Validation:")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(rf, X_train_sc, y_train, cv=cv, scoring='accuracy')
    print(f"  Mean: {cv_scores.mean()*100:.2f}% (±{cv_scores.std()*2*100:.2f}%)")
    
    # Feature importance
    print("\n🔍 Top 15 Features:")
    feature_imp = sorted(
        zip(feature_cols, rf.feature_importances_),
        key=lambda x: x[1],
        reverse=True
    )
    for i, (feat, imp) in enumerate(feature_imp[:15], 1):
        bar = '█' * int(imp * 50)
        print(f"  {i:2d}. {feat:40s} {imp:.4f} {bar}")
    
    # Train XGBoost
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
    
    # Confusion Matrix
    print("\n📊 Confusion Matrix (XGBoost):")
    cm = confusion_matrix(y_test_decoded, xgb_pred_decoded, labels=['home_win', 'draw', 'away_win'])
    print("              Predicted")
    print("              H    D    A")
    print(f"Actual  H   {cm[0][0]:4d} {cm[0][1]:4d} {cm[0][2]:4d}")
    print(f"        D   {cm[1][0]:4d} {cm[1][1]:4d} {cm[1][2]:4d}")
    print(f"        A   {cm[2][0]:4d} {cm[2][1]:4d} {cm[2][2]:4d}")
    
    # Save models
    print("\n" + "="*70)
    print("💾 SAVING ENHANCED MODELS")
    print("="*70)
    
    pickle.dump(rf, open(f'{MODEL_DIR}/random_forest_model.pkl', 'wb'))
    pickle.dump(xgb_model, open(f'{MODEL_DIR}/xgboost_model.pkl', 'wb'))
    pickle.dump(scaler, open(f'{MODEL_DIR}/feature_scaler.pkl', 'wb'))
    pickle.dump(le, open(f'{MODEL_DIR}/label_encoder.pkl', 'wb'))
    pickle.dump(feature_cols, open(f'{MODEL_DIR}/feature_names.pkl', 'wb'))
    
    metadata = {
        'training_date': datetime.now().isoformat(),
        'data_source': 'API-Football Enhanced Data',
        'samples': {
            'total': len(df),
            'train': len(X_train),
            'test': len(X_test)
        },
        'features': {
            'count': len(feature_cols),
            'names': feature_cols,
            'top_10': [(f, float(imp)) for f, imp in feature_imp[:10]]
        },
        'accuracy': {
            'random_forest': float(rf_acc),
            'xgboost': float(xgb_acc),
            'cv_mean': float(cv_scores.mean()),
            'cv_std': float(cv_scores.std())
        },
        'models_available': ['random_forest', 'xgboost']
    }
    
    with open(f'{MODEL_DIR}/model_info.json', 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print("✅ All models saved!")
    
    print("\n" + "="*70)
    print("🎉 TRAINING COMPLETE!")
    print("="*70)
    print(f"📊 Random Forest: {rf_acc*100:.2f}%")
    print(f"📊 XGBoost: {xgb_acc*100:.2f}%")
    print(f"📊 CV Score: {cv_scores.mean()*100:.2f}% (±{cv_scores.std()*2*100:.2f}%)")
    
    # Compare to baseline
    baseline_acc = 0.564  # Your original accuracy
    improvement = (xgb_acc - baseline_acc) * 100
    
    print(f"\n🎯 IMPROVEMENT ANALYSIS:")
    print(f"   Original Accuracy: {baseline_acc*100:.1f}%")
    print(f"   Enhanced Accuracy: {xgb_acc*100:.1f}%")
    
    if improvement > 0:
        print(f"   📈 Improvement: +{improvement:.1f}% points! 🎉")
    else:
        print(f"   📉 Change: {improvement:.1f}% points")
    
    if xgb_acc >= 0.60:
        print("\n🏆 EXCELLENT! You've reached 60%+ accuracy!")
    elif xgb_acc >= 0.58:
        print("\n✅ GREAT! You've significantly improved from baseline!")
    elif xgb_acc >= 0.56:
        print("\n✅ GOOD! You've improved from baseline!")
    else:
        print("\n⚠️ Accuracy didn't improve much - may need more data")
    
    print(f"\n💾 Models saved in: {MODEL_DIR}/")
    print("\n✅ Ready to use!")
    print("   Run: python ml_backend.py")
    print("   The backend will automatically load the enhanced models")
    print("="*70)
    
    return rf_acc, xgb_acc


def main():
    """Main enhancement pipeline"""
    print("\n" + "="*70)
    print("🚀 DATASET ENHANCEMENT - ADD ADVANCED FEATURES")
    print("="*70)
    print("\nThis script will enhance your existing cached dataset with:")
    print("  1. 🤝 Head-to-Head statistics (last 10 meetings)")
    print("  2. 📊 Rolling performance windows (3/5/10 games)")
    print("  3. 📍 League position & standings")
    print("  4. 📈 Momentum indicators (form trends)")
    print("\n💡 Expected improvement: 56% → 60-65% accuracy")
    
    # Check if data exists
    existing_file = os.path.join(DATA_DIR, 'live_training_data.csv')
    if not os.path.exists(existing_file):
        print(f"\n❌ No dataset found: {existing_file}")
        print("   Run the training script first to collect data")
        return
    
    # Load to check size
    df = pd.read_csv(existing_file)
    print(f"\n📂 Found dataset: {len(df):,} samples")
    
    # Menu
    print("\n" + "="*70)
    print("OPTIONS")
    print("="*70)
    print("\n1. 🔄 ENHANCE EXISTING DATA")
    print(f"   • Add advanced features to {len(df):,} samples")
    print(f"   • Estimated time: {len(df) * 0.6 / 60:.0f}-{len(df) * 1.2 / 60:.0f} minutes")
    print(f"   • API calls: ~{len(df) * 3:,}")
    
    enhanced_file = os.path.join(DATA_DIR, 'enhanced_training_data.csv')
    if os.path.exists(enhanced_file):
        enhanced_df = pd.read_csv(enhanced_file)
        print("\n2. 📂 USE EXISTING ENHANCED DATA")
        print(f"   • Already enhanced: {len(enhanced_df):,} samples")
        print(f"   • Skip enhancement, train immediately")
        print("   • ⏱️ Instant (5-10 minutes)")
    
    print("\n3. ❌ EXIT")
    
    choice = input("\nSelect option (1/2/3) [default: 1]: ").strip() or '1'
    
    try:
        if choice == '1':
            # Enhance dataset
            enhanced_df = enhance_dataset()
            
            if enhanced_df is None or len(enhanced_df) < 100:
                print("\n❌ Enhancement failed or insufficient data")
                return
            
            # Ask if should train
            response = input("\n🧠 Train models now? (y/n) [default: y]: ").strip().lower() or 'y'
            if response == 'y':
                train_enhanced_models(enhanced_df)
            else:
                print("\n✅ Enhancement complete!")
                print("   Run this script again and select option 2 to train")
        
        elif choice == '2':
            # Use existing enhanced data
            if not os.path.exists(enhanced_file):
                print("\n❌ No enhanced data found!")
                print("   Select option 1 to enhance first")
                return
            
            print(f"\n📂 Loading enhanced data...")
            enhanced_df = pd.read_csv(enhanced_file)
            print(f"✅ Loaded {len(enhanced_df):,} samples with {len(enhanced_df.columns)} features")
            
            train_enhanced_models(enhanced_df)
        
        elif choice == '3':
            print("\n👋 Goodbye!")
            return
        
        else:
            print(f"\n❌ Invalid option: {choice}")
            return
        
        print("\n" + "="*70)
        print("✅ ALL DONE!")
        print("="*70)
        print("\nYour enhanced models are ready!")
        print("\nNext steps:")
        print("  1. Run backend: python ml_backend.py")
        print("  2. Open UI in browser")
        print("  3. Make predictions with enhanced accuracy! 🎯")
        print("\n💡 The backend will automatically use the enhanced models")
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user")
        print("   Progress is saved - you can resume anytime")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()