"""
ADVANCED ML SPORTS PREDICTOR with Feature Engineering
=====================================================

Features:
1. Comprehensive feature engineering (30+ features)
2. Ensemble methods (Random Forest, XGBoost, Gradient Boosting)
3. Probability calibration
4. Form analysis with exponential weighting
5. Head-to-head statistics
6. Performance metrics tracking
7. Explainable predictions
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.calibration import CalibratedClassifierCV
import xgboost as xgb
from scipy.stats import poisson
import pickle
import warnings
warnings.filterwarnings('ignore')


class AdvancedFeatureEngineer:
    """
    Advanced feature engineering for sports prediction
    """
    
    def __init__(self):
        self.feature_names = []
    
    def extract_features(self, home_stats, away_stats, h2h_stats=None):
        """
        Extract comprehensive features from team statistics
        
        Returns: Dictionary of features
        """
        features = {}
        
        # === HOME TEAM FEATURES ===
        home_features = self._extract_team_features(home_stats, venue='home', prefix='home_')
        features.update(home_features)
        
        # === AWAY TEAM FEATURES ===
        away_features = self._extract_team_features(away_stats, venue='away', prefix='away_')
        features.update(away_features)
        
        # === RELATIVE FEATURES (Comparison) ===
        relative_features = self._calculate_relative_features(home_features, away_features)
        features.update(relative_features)
        
        # === HEAD-TO-HEAD FEATURES ===
        if h2h_stats:
            h2h_features = self._extract_h2h_features(h2h_stats)
            features.update(h2h_features)
        else:
            # Add default h2h features
            features.update({
                'h2h_home_wins': 0.333,
                'h2h_draws': 0.333,
                'h2h_away_wins': 0.333,
                'h2h_avg_goals': 2.5,
                'h2h_btts_rate': 0.5
            })
        
        # === ADVANCED METRICS ===
        advanced_features = self._calculate_advanced_metrics(home_stats, away_stats)
        features.update(advanced_features)
        
        self.feature_names = list(features.keys())
        return features
    
    def _extract_team_features(self, stats, venue='total', prefix=''):
        """Extract features for a single team"""
        features = {}
        
        # Basic match statistics
        matches_played = stats.get('fixtures', {}).get('played', {}).get(venue, 0)
        if matches_played == 0:
            matches_played = stats.get('fixtures', {}).get('played', {}).get('total', 1)
        
        wins = stats.get('fixtures', {}).get('wins', {}).get(venue, 0)
        draws = stats.get('fixtures', {}).get('draws', {}).get(venue, 0)
        losses = stats.get('fixtures', {}).get('loses', {}).get(venue, 0)
        
        # Win/Draw/Loss rates
        features[f'{prefix}win_rate'] = wins / max(matches_played, 1)
        features[f'{prefix}draw_rate'] = draws / max(matches_played, 1)
        features[f'{prefix}loss_rate'] = losses / max(matches_played, 1)
        
        # Points per game (3 for win, 1 for draw)
        total_points = (wins * 3) + draws
        features[f'{prefix}points_per_game'] = total_points / max(matches_played, 1)
        
        # Goal statistics
        goals_for = stats.get('goals', {}).get('for', {}).get('total', {}).get(venue, 0)
        goals_against = stats.get('goals', {}).get('against', {}).get('total', {}).get(venue, 0)
        
        features[f'{prefix}goals_scored_per_game'] = goals_for / max(matches_played, 1)
        features[f'{prefix}goals_conceded_per_game'] = goals_against / max(matches_played, 1)
        features[f'{prefix}goal_difference_per_game'] = (goals_for - goals_against) / max(matches_played, 1)
        
        # Attack and defense strength
        avg_goals = 1.5  # League average assumption
        features[f'{prefix}attack_strength'] = (goals_for / max(matches_played, 1)) / avg_goals
        features[f'{prefix}defense_strength'] = 1 - ((goals_conceded_per_game := goals_against / max(matches_played, 1)) / avg_goals)
        
        # Clean sheets and failed to score
        clean_sheets = stats.get('clean_sheet', {}).get(venue, 0)
        failed_to_score = stats.get('failed_to_score', {}).get(venue, 0)
        
        features[f'{prefix}clean_sheet_rate'] = clean_sheets / max(matches_played, 1)
        features[f'{prefix}failed_to_score_rate'] = failed_to_score / max(matches_played, 1)
        features[f'{prefix}scoring_consistency'] = 1 - (failed_to_score / max(matches_played, 1))
        
        # Form analysis (weighted recent performance)
        form_string = stats.get('form', '')
        features[f'{prefix}form_score'] = self._calculate_weighted_form(form_string)
        features[f'{prefix}recent_form_5'] = self._calculate_form_score(form_string[:5])
        features[f'{prefix}recent_form_3'] = self._calculate_form_score(form_string[:3])
        
        # Streaks
        features[f'{prefix}current_streak'] = self._calculate_current_streak(form_string)
        
        # Average goals in matches
        avg_total_goals_for = stats.get('goals', {}).get('for', {}).get('average', {}).get(venue, '0')
        avg_total_goals_against = stats.get('goals', {}).get('against', {}).get('average', {}).get(venue, '0')
        
        try:
            features[f'{prefix}avg_total_goals'] = float(avg_total_goals_for) + float(avg_total_goals_against)
        except:
            features[f'{prefix}avg_total_goals'] = 2.5
        
        return features
    
    def _calculate_weighted_form(self, form_string, max_games=10):
        """
        Calculate form with exponential decay weighting
        More recent games have higher weight
        """
        if not form_string:
            return 0.5
        
        form_map = {'W': 1.0, 'D': 0.5, 'L': 0.0}
        weights = []
        scores = []
        
        # Exponential decay: most recent game has highest weight
        decay_factor = 0.85
        
        for i, result in enumerate(form_string[:max_games]):
            weight = decay_factor ** i
            score = form_map.get(result.upper(), 0.5)
            
            weights.append(weight)
            scores.append(score)
        
        if not weights:
            return 0.5
        
        weighted_sum = sum(s * w for s, w in zip(scores, weights))
        weight_sum = sum(weights)
        
        return weighted_sum / weight_sum if weight_sum > 0 else 0.5
    
    def _calculate_form_score(self, form_string):
        """Simple form score (proportion of wins)"""
        if not form_string:
            return 0.5
        
        form_map = {'W': 1.0, 'D': 0.5, 'L': 0.0}
        scores = [form_map.get(r.upper(), 0.5) for r in form_string]
        
        return np.mean(scores) if scores else 0.5
    
    def _calculate_current_streak(self, form_string):
        """
        Calculate current winning/losing streak
        Positive = winning streak, Negative = losing streak
        """
        if not form_string:
            return 0
        
        streak = 0
        current_type = None
        
        for result in form_string:
            if result == 'W':
                if current_type == 'W' or current_type is None:
                    streak += 1
                    current_type = 'W'
                else:
                    break
            elif result == 'L':
                if current_type == 'L' or current_type is None:
                    streak -= 1
                    current_type = 'L'
                else:
                    break
            else:  # Draw
                break
        
        return streak / 10.0  # Normalize
    
    def _calculate_relative_features(self, home_features, away_features):
        """Calculate relative strength features between teams"""
        relative = {}
        
        # Key comparison features
        comparison_keys = [
            'win_rate', 'points_per_game', 'form_score',
            'goals_scored_per_game', 'goals_conceded_per_game',
            'goal_difference_per_game', 'attack_strength',
            'defense_strength', 'clean_sheet_rate'
        ]
        
        for key in comparison_keys:
            home_key = f'home_{key}'
            away_key = f'away_{key}'
            
            if home_key in home_features and away_key in away_features:
                home_val = home_features[home_key]
                away_val = away_features[away_key]
                
                # Difference
                relative[f'diff_{key}'] = home_val - away_val
                
                # Ratio (avoid division by zero)
                if away_val != 0:
                    relative[f'ratio_{key}'] = home_val / away_val
                else:
                    relative[f'ratio_{key}'] = home_val * 2  # Default multiplier
        
        return relative
    
    def _extract_h2h_features(self, h2h_stats):
        """Extract head-to-head historical features"""
        features = {}
        
        if not h2h_stats or len(h2h_stats) == 0:
            return {
                'h2h_home_wins': 0.333,
                'h2h_draws': 0.333,
                'h2h_away_wins': 0.333,
                'h2h_avg_goals': 2.5,
                'h2h_btts_rate': 0.5
            }
        
        home_wins = 0
        away_wins = 0
        draws = 0
        total_goals = 0
        both_scored = 0
        
        for match in h2h_stats[:10]:  # Last 10 H2H matches
            home_goals = match.get('goals', {}).get('home', 0)
            away_goals = match.get('goals', {}).get('away', 0)
            
            if home_goals > away_goals:
                home_wins += 1
            elif away_goals > home_goals:
                away_wins += 1
            else:
                draws += 1
            
            total_goals += home_goals + away_goals
            if home_goals > 0 and away_goals > 0:
                both_scored += 1
        
        total_matches = len(h2h_stats[:10])
        
        features['h2h_home_wins'] = home_wins / max(total_matches, 1)
        features['h2h_draws'] = draws / max(total_matches, 1)
        features['h2h_away_wins'] = away_wins / max(total_matches, 1)
        features['h2h_avg_goals'] = total_goals / max(total_matches, 1)
        features['h2h_btts_rate'] = both_scored / max(total_matches, 1)
        
        return features
    
    def _calculate_advanced_metrics(self, home_stats, away_stats):
        """Calculate advanced statistical metrics"""
        features = {}
        
        # Expected goals based on Poisson distribution
        home_attack = self._get_stat(home_stats, 'goals.for.total.home', 0)
        home_matches = self._get_stat(home_stats, 'fixtures.played.home', 1)
        home_lambda = home_attack / max(home_matches, 1)
        
        away_attack = self._get_stat(away_stats, 'goals.for.total.away', 0)
        away_matches = self._get_stat(away_stats, 'fixtures.played.away', 1)
        away_lambda = away_attack / max(away_matches, 1)
        
        features['expected_goals_home'] = home_lambda
        features['expected_goals_away'] = away_lambda
        features['expected_total_goals'] = home_lambda + away_lambda
        
        # Poisson probabilities
        features['poisson_home_win_prob'] = self._poisson_win_probability(home_lambda, away_lambda, 'home')
        features['poisson_draw_prob'] = self._poisson_win_probability(home_lambda, away_lambda, 'draw')
        features['poisson_away_win_prob'] = self._poisson_win_probability(home_lambda, away_lambda, 'away')
        
        return features
    
    def _get_stat(self, stats, path, default=0):
        """Safely get nested stat value"""
        keys = path.split('.')
        value = stats
        
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key, default)
            else:
                return default
        
        return value if value is not None else default
    
    def _poisson_win_probability(self, lambda_home, lambda_away, outcome, max_goals=10):
        """Calculate win probability using Poisson distribution"""
        prob = 0.0
        
        for home_goals in range(max_goals):
            for away_goals in range(max_goals):
                prob_score = (poisson.pmf(home_goals, lambda_home) * 
                             poisson.pmf(away_goals, lambda_away))
                
                if outcome == 'home' and home_goals > away_goals:
                    prob += prob_score
                elif outcome == 'away' and away_goals > home_goals:
                    prob += prob_score
                elif outcome == 'draw' and home_goals == away_goals:
                    prob += prob_score
        
        return prob


class EnsemblePredictor:
    """
    Ensemble predictor combining multiple ML models
    """
    
    def __init__(self):
        self.models = {}
        self.weights = {}
        self.scaler = StandardScaler()
        self.label_encoder = LabelEncoder()
        self.feature_engineer = AdvancedFeatureEngineer()
        self.is_trained = False
    
    def train(self, X, y):
        """
        Train ensemble of models
        
        Args:
            X: Feature matrix (numpy array or pandas DataFrame)
            y: Target labels
        """
        print("🚀 Training Ensemble Models...")
        
        # Encode labels
        y_encoded = self.label_encoder.fit_transform(y)
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        # Train Random Forest
        print("  🌲 Training Random Forest...")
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
        rf.fit(X_scaled, y_encoded)
        self.models['random_forest'] = CalibratedClassifierCV(rf, method='sigmoid', cv=5)
        self.models['random_forest'].fit(X_scaled, y_encoded)
        
        # Train XGBoost
        print("  🚀 Training XGBoost...")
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
        xgb_model.fit(X_scaled, y_encoded)
        self.models['xgboost'] = CalibratedClassifierCV(xgb_model, method='sigmoid', cv=5)
        self.models['xgboost'].fit(X_scaled, y_encoded)
        
        # Train Gradient Boosting
        print("  📈 Training Gradient Boosting...")
        gb = GradientBoostingClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.1,
            subsample=0.8,
            random_state=42
        )
        gb.fit(X_scaled, y_encoded)
        self.models['gradient_boosting'] = CalibratedClassifierCV(gb, method='sigmoid', cv=5)
        self.models['gradient_boosting'].fit(X_scaled, y_encoded)
        
        # Set equal weights (can be optimized later)
        self.weights = {
            'random_forest': 0.35,
            'xgboost': 0.40,
            'gradient_boosting': 0.25
        }
        
        self.is_trained = True
        print("✅ Ensemble training complete!")
        
        return self
    
    def predict_proba(self, X):
        """
        Predict probabilities using weighted ensemble
        
        Returns: Probability matrix
        """
        if not self.is_trained:
            raise ValueError("Models not trained yet!")
        
        X_scaled = self.scaler.transform(X)
        
        # Get predictions from each model
        predictions = []
        for model_name, model in self.models.items():
            proba = model.predict_proba(X_scaled)
            weight = self.weights[model_name]
            predictions.append(proba * weight)
        
        # Weighted average
        ensemble_proba = np.sum(predictions, axis=0)
        
        # Normalize to ensure probabilities sum to 1
        ensemble_proba = ensemble_proba / ensemble_proba.sum(axis=1, keepdims=True)
        
        return ensemble_proba
    
    def predict(self, X):
        """Predict class labels"""
        proba = self.predict_proba(X)
        return self.label_encoder.inverse_transform(np.argmax(proba, axis=1))
    
    def predict_match(self, home_stats, away_stats, h2h_stats=None):
        """
        Predict a single match outcome
        
        Returns: Dictionary with prediction details
        """
        # Extract features
        features = self.feature_engineer.extract_features(home_stats, away_stats, h2h_stats)
        
        # Convert to array
        feature_array = np.array([list(features.values())])
        
        # Get probabilities
        proba = self.predict_proba(feature_array)[0]
        
        # Map to outcomes
        classes = self.label_encoder.classes_
        outcome_probs = {
            'home_win': 0.0,
            'draw': 0.0,
            'away_win': 0.0
        }
        
        for i, class_name in enumerate(classes):
            if class_name in outcome_probs:
                outcome_probs[class_name] = float(proba[i])
        
        # Determine prediction
        predicted_outcome = max(outcome_probs, key=outcome_probs.get)
        confidence = max(outcome_probs.values())
        
        # Calculate confidence score (0-100)
        confidence_score = self._calculate_confidence_score(outcome_probs, features)
        
        return {
            'probabilities': {
                'home_win': round(outcome_probs['home_win'] * 100, 1),
                'draw': round(outcome_probs['draw'] * 100, 1),
                'away_win': round(outcome_probs['away_win'] * 100, 1)
            },
            'predicted_outcome': predicted_outcome,
            'confidence': round(confidence_score, 1),
            'expected_goals': {
                'home': round(features.get('expected_goals_home', 1.5), 2),
                'away': round(features.get('expected_goals_away', 1.5), 2)
            },
            'key_features': self._get_key_features(features),
            'model_agreement': self._calculate_model_agreement(feature_array)
        }
    
    def _calculate_confidence_score(self, outcome_probs, features):
        """Calculate overall confidence score (0-100)"""
        # Base confidence from probability spread
        max_prob = max(outcome_probs.values())
        second_prob = sorted(outcome_probs.values())[-2]
        prob_gap = max_prob - second_prob
        
        confidence = 60  # Base confidence
        
        # Probability gap factor
        if prob_gap > 0.3:
            confidence += 25
        elif prob_gap > 0.2:
            confidence += 15
        elif prob_gap > 0.1:
            confidence += 5
        else:
            confidence -= 10
        
        # Form consistency factor
        home_form = features.get('home_form_score', 0.5)
        away_form = features.get('away_form_score', 0.5)
        
        if abs(home_form - away_form) > 0.3:
            confidence += 10
        
        return min(max(confidence, 50), 95)
    
    def _get_key_features(self, features):
        """Get most important features for explanation"""
        key_feature_names = [
            'home_form_score', 'away_form_score',
            'diff_win_rate', 'diff_points_per_game',
            'expected_goals_home', 'expected_goals_away'
        ]
        
        key_features = {}
        for name in key_feature_names:
            if name in features:
                key_features[name] = round(features[name], 3)
        
        return key_features
    
    def _calculate_model_agreement(self, X):
        """Calculate how much models agree on prediction"""
        predictions = []
        
        X_scaled = self.scaler.transform(X)
        
        for model in self.models.values():
            pred = model.predict(X_scaled)[0]
            predictions.append(pred)
        
        # Count most common prediction
        unique, counts = np.unique(predictions, return_counts=True)
        agreement = max(counts) / len(predictions)
        
        return round(agreement * 100, 1)
    
    def save_models(self, directory='models'):
        """Save trained models"""
        import os
        os.makedirs(directory, exist_ok=True)
        
        # Save each model
        for name, model in self.models.items():
            path = os.path.join(directory, f'{name}_calibrated.pkl')
            with open(path, 'wb') as f:
                pickle.dump(model, f)
        
        # Save scaler and encoder
        with open(os.path.join(directory, 'scaler.pkl'), 'wb') as f:
            pickle.dump(self.scaler, f)
        
        with open(os.path.join(directory, 'label_encoder.pkl'), 'wb') as f:
            pickle.dump(self.label_encoder, f)
        
        # Save feature engineer
        with open(os.path.join(directory, 'feature_engineer.pkl'), 'wb') as f:
            pickle.dump(self.feature_engineer, f)
        
        print(f"✅ Models saved to {directory}/")
    
    def load_models(self, directory='models'):
        """Load trained models"""
        import os
        
        # Load models
        for name in ['random_forest', 'xgboost', 'gradient_boosting']:
            path = os.path.join(directory, f'{name}_calibrated.pkl')
            if os.path.exists(path):
                with open(path, 'rb') as f:
                    self.models[name] = pickle.load(f)
        
        # Load scaler and encoder
        with open(os.path.join(directory, 'scaler.pkl'), 'rb') as f:
            self.scaler = pickle.load(f)
        
        with open(os.path.join(directory, 'label_encoder.pkl'), 'rb') as f:
            self.label_encoder = pickle.load(f)
        
        # Load feature engineer
        with open(os.path.join(directory, 'feature_engineer.pkl'), 'rb') as f:
            self.feature_engineer = pickle.load(f)
        
        self.is_trained = True
        print(f"✅ Models loaded from {directory}/")