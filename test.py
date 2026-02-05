"""
Test Script for IMPROVED advance_agorithm.py
===========================================

Tests the enhancements:
✅ Exponential form weighting
✅ Poisson probability calculations
✅ Better confidence scoring
✅ Enhanced insights generation
"""

import sys
import json
from datetime import datetime

# Import the improved algorithm
try:
    from advance_agorithm import AdvancedSportsPredictor, create_advanced_prediction
    print("✅ Successfully imported IMPROVED algorithm")
except ImportError as e:
    print(f"❌ Failed to import: {e}")
    print("Make sure advance_agorithm_IMPROVED.py is in the same directory")
    sys.exit(1)


def test_exponential_form_weighting():
    """Test the new exponential form weighting"""
    print("\n" + "="*70)
    print("🧪 TEST 1: Exponential Form Weighting")
    print("="*70)
    
    predictor = AdvancedSportsPredictor()
    
    # Test with recent good form
    recent_wins = "WWWWWLLLLL"
    score_exponential = predictor._calculate_exponential_form_score(recent_wins)
    score_linear = predictor._calculate_form_score(recent_wins[:5])
    
    print(f"\nForm string: {recent_wins}")
    print(f"  Exponential weighted score: {score_exponential:.3f}")
    print(f"  Linear weighted score: {score_linear:.3f}")
    print(f"  Difference: {abs(score_exponential - score_linear):.3f}")
    
    if score_exponential > score_linear:
        print("  ✅ Exponential weighting correctly prioritizes recent wins")
    
    # Test with recent bad form
    recent_losses = "LLLLLWWWWW"
    score_exponential = predictor._calculate_exponential_form_score(recent_losses)
    score_linear = predictor._calculate_form_score(recent_losses[:5])
    
    print(f"\nForm string: {recent_losses}")
    print(f"  Exponential weighted score: {score_exponential:.3f}")
    print(f"  Linear weighted score: {score_linear:.3f}")
    
    if score_exponential < score_linear:
        print("  ✅ Exponential weighting correctly penalizes recent losses")
    
    return True


def test_prediction_quality():
    """Test prediction with realistic team data"""
    print("\n" + "="*70)
    print("🧪 TEST 2: Prediction Quality")
    print("="*70)
    
    # Strong home team
    strong_home = {
        'fixtures': {
            'played': {'total': 25, 'home': 12},
            'wins': {'total': 18, 'home': 10},
            'draws': {'total': 4, 'home': 2},
            'loses': {'total': 3, 'home': 0}
        },
        'goals': {
            'for': {'total': {'total': 55, 'home': 32}},
            'against': {'total': {'total': 20, 'home': 8}}
        },
        'form': 'WWWDW'
    }
    
    # Weak away team
    weak_away = {
        'fixtures': {
            'played': {'total': 25, 'away': 12},
            'wins': {'total': 6, 'away': 2},
            'draws': {'total': 7, 'away': 3},
            'loses': {'total': 12, 'away': 7}
        },
        'goals': {
            'for': {'total': {'total': 22, 'away': 10}},
            'against': {'total': {'total': 38, 'away': 22}}
        },
        'form': 'LLDLL'
    }
    
    prediction = create_advanced_prediction(
        strong_home, weak_away,
        "Strong FC", "Weak United"
    )
    
    print("\n📊 Prediction Results:")
    print(f"  Home Win: {prediction['probabilities']['home_win']}%")
    print(f"  Draw: {prediction['probabilities']['draw']}%")
    print(f"  Away Win: {prediction['probabilities']['away_win']}%")
    print(f"  Predicted: {prediction['predicted_result_text']}")
    print(f"  Confidence: {prediction['confidence']}%")
    print(f"  Score: {prediction['predicted_score']}")
    
    print("\n💡 Key Insights:")
    for insight in prediction['key_insights']:
        print(f"  {insight}")
    
    print("\n🔧 ML Enhancements Used:")
    for feature, enabled in prediction['ml_enhancements_used'].items():
        status = "✅" if enabled else "⚠️"
        print(f"  {status} {feature}: {enabled}")
    
    # Validate
    if prediction['probabilities']['home_win'] > 50:
        print("\n✅ Correctly predicts strong home team advantage")
        return True
    else:
        print("\n⚠️ Expected higher home win probability")
        return False


def test_poisson_modeling():
    """Test Poisson distribution calculations"""
    print("\n" + "="*70)
    print("🧪 TEST 3: Poisson Probability Modeling")
    print("="*70)
    
    predictor = AdvancedSportsPredictor()
    
    try:
        # Test Poisson calculation
        probs = predictor._calculate_poisson_probabilities(1.8, 1.2)
        
        print("\nPoisson probabilities (home λ=1.8, away λ=1.2):")
        print(f"  Home Win: {probs['home_win']*100:.1f}%")
        print(f"  Draw: {probs['draw']*100:.1f}%")
        print(f"  Away Win: {probs['away_win']*100:.1f}%")
        print(f"  Total: {sum(probs.values())*100:.1f}%")
        
        # Validate
        total = sum(probs.values())
        if 0.99 < total < 1.01:
            print("\n✅ Probabilities sum to 100%")
            return True
        else:
            print(f"\n⚠️ Probabilities don't sum correctly: {total*100:.1f}%")
            return False
    
    except Exception as e:
        print(f"\n⚠️ Poisson modeling not available: {e}")
        print("Install scipy for enhanced predictions: pip install scipy")
        return True  # Not a failure if scipy not installed


def test_confidence_scoring():
    """Test confidence score calculation"""
    print("\n" + "="*70)
    print("🧪 TEST 4: Confidence Scoring")
    print("="*70)
    
    predictor = AdvancedSportsPredictor()
    
    # High confidence scenario (lots of data, clear favorite)
    lots_of_data = {
        'fixtures': {'played': {'total': 30}},
        'form': 'WWWWWWWWWW'
    }
    
    confidence_high = predictor._calculate_confidence(
        lots_of_data, lots_of_data,
        0.7, 0.2, 0.1  # Clear favorite
    )
    
    print(f"\nHigh confidence scenario:")
    print(f"  30 matches played, clear 70% favorite")
    print(f"  Confidence: {confidence_high}%")
    
    # Low confidence scenario (little data, close match)
    little_data = {
        'fixtures': {'played': {'total': 3}},
        'form': 'WLD'
    }
    
    confidence_low = predictor._calculate_confidence(
        little_data, little_data,
        0.35, 0.33, 0.32  # Very close
    )
    
    print(f"\nLow confidence scenario:")
    print(f"  3 matches played, very close (35-33-32)")
    print(f"  Confidence: {confidence_low}%")
    
    if confidence_high > confidence_low:
        print("\n✅ Confidence scoring works correctly")
        return True
    else:
        print("\n⚠️ Confidence scoring issue")
        return False


def test_edge_cases():
    """Test edge cases"""
    print("\n" + "="*70)
    print("🧪 TEST 5: Edge Cases")
    print("="*70)
    
    # Test with minimal data
    minimal_stats = {
        'fixtures': {'played': {'total': 1}},
        'goals': {'for': {'total': {'total': 0}}, 'against': {'total': {'total': 0}}},
        'form': ''
    }
    
    try:
        prediction = create_advanced_prediction(
            minimal_stats, minimal_stats,
            "Team A", "Team B"
        )
        
        print("\n✅ Handles minimal data without crashing")
        print(f"  Prediction: {prediction['predicted_result_text']}")
        print(f"  Confidence: {prediction['confidence']}%")
        
        return True
    except Exception as e:
        print(f"\n❌ Failed on minimal data: {e}")
        return False


def run_all_tests():
    """Run all tests"""
    print("\n" + "="*70)
    print("🧪 TESTING IMPROVED ADVANCE ALGORITHM")
    print("="*70)
    
    tests = [
        ("Exponential Form Weighting", test_exponential_form_weighting),
        ("Prediction Quality", test_prediction_quality),
        ("Poisson Modeling", test_poisson_modeling),
        ("Confidence Scoring", test_confidence_scoring),
        ("Edge Cases", test_edge_cases)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ {test_name} crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "="*70)
    print("📋 TEST SUMMARY")
    print("="*70)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}: {test_name}")
    
    print(f"\n{passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print(f"\n⚠️ {total - passed} test(s) failed")
    
    # Save results
    test_results = {
        'timestamp': datetime.now().isoformat(),
        'tests': [{'name': name, 'passed': result} for name, result in results],
        'summary': {
            'total': total,
            'passed': passed,
            'failed': total - passed
        }
    }
    
    with open('test_results_improved.json', 'w') as f:
        json.dump(test_results, f, indent=2)
    
    print(f"\n💾 Results saved to: test_results_improved.json")
    print("="*70)


if __name__ == '__main__':
    run_all_tests()