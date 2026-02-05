import React, { useState, useEffect } from 'react';
import { TrendingUp, Activity, Target, AlertCircle, Trophy, Users, RefreshCw, CheckCircle, Calendar, Brain, Zap, BarChart3 } from 'lucide-react';

const SportsPredictor = () => {
  const [leagues, setLeagues] = useState([]);
  const [selectedLeague, setSelectedLeague] = useState('');
  const [teams, setTeams] = useState([]);
  const [homeTeam, setHomeTeam] = useState('');
  const [awayTeam, setAwayTeam] = useState('');
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [apiStatus, setApiStatus] = useState('');
  const [apiTested, setApiTested] = useState(false);
  const [currentSeason, setCurrentSeason] = useState('2024');
  const [mlStatus, setMlStatus] = useState(null);

  // ML Backend URL
  const BACKEND_URL = 'http://localhost:5000/api';

  const getCurrentSeason = () => {
    const now = new Date();
    const year = now.getFullYear();
    const month = now.getMonth() + 1;
    
    if (month >= 1 && month <= 7) {
      return `${year - 1}`;
    } else {
      return `${year}`;
    }
  };

  useEffect(() => {
    const season = getCurrentSeason();
    setCurrentSeason(season);
    fetchPopularLeagues();
  }, []);

  const testApiConnection = async () => {
    setApiStatus('Testing API connection...');
    setApiTested(false);
    
    try {
      const response = await fetch(`${BACKEND_URL}/status`);
      
      if (!response.ok) {
        throw new Error('Backend server not responding');
      }
      
      const data = await response.json();
      console.log('API Status Response:', data);
      
      if (data.response) {
        const { current, limit_day } = data.response.requests;
        setApiStatus(`✓ API Connected! Requests: ${current}/${limit_day} used today`);
        setApiTested(true);
        
        // Check ML status
        if (data.ml_status) {
          setMlStatus(data.ml_status);
        }
      } else {
        setApiStatus('✗ API connection failed. Check your API key.');
        setApiTested(false);
      }
    } catch (err) {
      setApiStatus(`✗ Connection Error: ${err.message}. Make sure backend server is running`);
      setApiTested(false);
      console.error('API Test Error:', err);
    }
  };

  const fetchPopularLeagues = async () => {
    setLoading(true);
    try {
      const popularLeagues = [
        { id: 39, name: 'Premier League', country: 'England' },
        { id: 140, name: 'La Liga', country: 'Spain' },
        { id: 135, name: 'Serie A', country: 'Italy' },
        { id: 78, name: 'Bundesliga', country: 'Germany' },
        { id: 61, name: 'Ligue 1', country: 'France' },
      ];
      setLeagues(popularLeagues);
      setLoading(false);
    } catch (err) {
      setError('Failed to load leagues');
      setLoading(false);
    }
  };

  const fetchTeams = async (leagueId) => {
    setLoading(true);
    setError('');
    setTeams([]);
    setHomeTeam('');
    setAwayTeam('');
    setPrediction(null);
    
    try {
      const response = await fetch(
        `${BACKEND_URL}/teams?league=${leagueId}&season=${currentSeason}`
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || `API Error: ${response.status}`);
      }
      
      if (data.response && data.response.length > 0) {
        setTeams(data.response);
        setError('');
      } else {
        setError(`⚠️ No teams found for this league in ${currentSeason} season.`);
      }
      
      setLoading(false);
    } catch (err) {
      console.error('Fetch Teams Error:', err);
      setError(err.message || 'Failed to fetch teams. Make sure backend server is running.');
      setLoading(false);
    }
  };

  const handleLeagueChange = (e) => {
    const leagueId = e.target.value;
    setSelectedLeague(leagueId);
    setPrediction(null);
    
    if (leagueId) {
      fetchTeams(leagueId);
    } else {
      setTeams([]);
    }
  };

  const handlePredict = async () => {
    if (!homeTeam || !awayTeam) {
      setError('⚠️ Please select both teams');
      return;
    }

    if (homeTeam === awayTeam) {
      setError('⚠️ Please select different teams');
      return;
    }

    setLoading(true);
    setError('');
    setPrediction(null);

    try {
      console.log(`Generating ML prediction for ${currentSeason} season...`);
      
      // Call ML prediction endpoint
      const response = await fetch(`${BACKEND_URL}/predict`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          league_id: parseInt(selectedLeague),
          season: parseInt(currentSeason),
          home_team_id: parseInt(homeTeam),
          away_team_id: parseInt(awayTeam)
        })
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || 'Failed to generate prediction');
      }

      const data = await response.json();
      console.log('ML Prediction:', data);
      
      setPrediction(data);
      setLoading(false);
    } catch (err) {
      console.error('Prediction Error:', err);
      setError(err.message || 'Failed to generate prediction. Please try again.');
      setLoading(false);
    }
  };

  const getTeamName = (teamId) => {
    const team = teams.find(t => t.team.id === parseInt(teamId));
    return team?.team?.name || 'Unknown';
  };

  const getResultColor = (probability) => {
    if (probability > 50) return 'text-green-600';
    if (probability > 30) return 'text-yellow-600';
    return 'text-gray-600';
  };

  const getSeasonDisplay = () => {
    const year = parseInt(currentSeason);
    return `${year}/${year + 1}`;
  };

  const getPredictionMethodBadge = () => {
    if (!prediction || !prediction.prediction) return null;
    
    const method = prediction.prediction.method;
    const modelsUsed = prediction.prediction.models_used || [];
    
    if (method === 'ml_ensemble') {
      return (
        <div className="inline-flex items-center gap-2 px-3 py-1 bg-purple-100 text-purple-800 rounded-full text-sm font-semibold">
          <Brain className="w-4 h-4" />
          ML Ensemble ({modelsUsed.join(' + ')})
        </div>
      );
    } else {
      return (
        <div className="inline-flex items-center gap-2 px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm font-semibold">
          <Zap className="w-4 h-4" />
          Rule-Based
        </div>
      );
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 p-4">
      <div className="max-w-6xl mx-auto">
        <div className="bg-white rounded-2xl shadow-2xl p-8 mb-6">
          <div className="text-center mb-8">
            <div className="flex items-center justify-center mb-4">
              <Trophy className="w-12 h-12 text-indigo-600 mr-3" />
              <div>
                <h1 className="text-4xl font-bold text-gray-800">AI Sports Predictor</h1>
                <p className="text-sm text-purple-600 font-semibold mt-1">🤖 Powered by Machine Learning</p>
              </div>
            </div>
            <p className="text-gray-600">Advanced Predictions Using Random Forest & XGBoost</p>
            
            <div className="mt-3 inline-flex items-center gap-2 px-4 py-2 bg-indigo-50 rounded-lg">
              <Calendar className="w-4 h-4 text-indigo-600" />
              <span className="text-sm font-semibold text-indigo-800">
                Current Season: {getSeasonDisplay()}
              </span>
            </div>
            
            <div className="mt-4 flex justify-center items-center gap-4 flex-wrap">
              <button
                onClick={testApiConnection}
                className="flex items-center gap-2 px-4 py-2 bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition"
              >
                <RefreshCw className="w-4 h-4" />
                Test API Connection
              </button>
              {apiStatus && (
                <div className={`flex items-center gap-2 px-4 py-2 rounded-lg ${
                  apiTested ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                }`}>
                  {apiTested ? <CheckCircle className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                  <span className="text-sm font-medium">{apiStatus}</span>
                </div>
              )}
            </div>
            
            {/* ML Status Badge */}
            {mlStatus && (
              <div className="mt-4 inline-block">
                <div className={`px-4 py-2 rounded-lg ${
                  mlStatus.models_loaded.length > 0 ? 'bg-purple-50 border-2 border-purple-200' : 'bg-gray-50 border-2 border-gray-200'
                }`}>
                  <div className="flex items-center gap-2">
                    <Brain className={`w-5 h-5 ${mlStatus.models_loaded.length > 0 ? 'text-purple-600' : 'text-gray-400'}`} />
                    <div className="text-left">
                      <div className="text-sm font-bold">
                        {mlStatus.models_loaded.length > 0 ? '🚀 ML Models Active' : '⚡ Rule-Based Mode'}
                      </div>
                      <div className="text-xs text-gray-600">
                        {mlStatus.models_loaded.length > 0 
                          ? `Models: ${mlStatus.models_loaded.join(', ')} | ${mlStatus.features_count} features`
                          : 'Run train_model.py to enable ML predictions'
                        }
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {error && (
            <div className="mb-6 bg-red-50 border-l-4 border-red-500 p-4 rounded">
              <div className="flex items-center">
                <AlertCircle className="text-red-500 mr-3" />
                <p className="text-red-700">{error}</p>
              </div>
            </div>
          )}

          <div className="space-y-6">
            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">
                Select League
              </label>
              <select
                value={selectedLeague}
                onChange={handleLeagueChange}
                className="w-full p-3 border-2 border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              >
                <option value="">Choose a league...</option>
                {leagues.map(league => (
                  <option key={league.id} value={league.id}>
                    {league.name} ({league.country})
                  </option>
                ))}
              </select>
            </div>

            {teams.length > 0 && (
              <div className="grid md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Home Team
                  </label>
                  <select
                    value={homeTeam}
                    onChange={(e) => {
                      setHomeTeam(e.target.value);
                      setPrediction(null);
                    }}
                    className="w-full p-3 border-2 border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent"
                  >
                    <option value="">Select home team...</option>
                    {teams.map(team => (
                      <option key={team.team.id} value={team.team.id}>
                        {team.team.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Away Team
                  </label>
                  <select
                    value={awayTeam}
                    onChange={(e) => {
                      setAwayTeam(e.target.value);
                      setPrediction(null);
                    }}
                    className="w-full p-3 border-2 border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  >
                    <option value="">Select away team...</option>
                    {teams.map(team => (
                      <option key={team.team.id} value={team.team.id}>
                        {team.team.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {loading && teams.length === 0 && (
              <div className="text-center py-8">
                <Activity className="w-12 h-12 animate-spin text-indigo-600 mx-auto mb-4" />
                <p className="text-gray-600">Loading teams for {getSeasonDisplay()} season...</p>
              </div>
            )}

            {teams.length > 0 && (
              <button
                onClick={handlePredict}
                disabled={loading || !homeTeam || !awayTeam}
                className="w-full bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 disabled:from-gray-400 disabled:to-gray-400 text-white font-bold py-4 px-6 rounded-lg transition duration-200 flex items-center justify-center shadow-lg"
              >
                {loading ? (
                  <>
                    <Activity className="animate-spin mr-2" />
                    Analyzing with AI...
                  </>
                ) : (
                  <>
                    <Brain className="mr-2" />
                    Generate AI Prediction
                  </>
                )}
              </button>
            )}

            {prediction && prediction.prediction && (
              <div className="mt-8 space-y-6">
                <div className="bg-gradient-to-r from-indigo-500 to-purple-600 rounded-xl p-6 text-white">
                  <div className="flex items-center justify-between mb-4 flex-wrap gap-3">
                    <h2 className="text-2xl font-bold">AI Match Prediction</h2>
                    <div className="flex items-center gap-3">
                      {getPredictionMethodBadge()}
                      <div className="flex items-center bg-white/20 px-3 py-1 rounded-full">
                        <TrendingUp className="mr-2" />
                        <span className="text-lg font-semibold">{prediction.confidence.toFixed(0)}% Confidence</span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="text-center">
                    <div className="text-3xl font-bold mb-2">
                      {getTeamName(homeTeam)} vs {getTeamName(awayTeam)}
                    </div>
                    <div className="text-4xl font-bold opacity-90">
                      Predicted: {prediction.predicted_score}
                    </div>
                    <div className="text-sm mt-2 opacity-80">
                      Based on {getSeasonDisplay()} season data
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-4">
                  <div className="bg-green-50 p-4 rounded-lg text-center border-2 border-green-200">
                    <div className="text-sm text-gray-600 mb-1">Home Win</div>
                    <div className={`text-3xl font-bold ${getResultColor(prediction.prediction.home_win)}`}>
                      {prediction.prediction.home_win.toFixed(1)}%
                    </div>
                  </div>

                  <div className="bg-yellow-50 p-4 rounded-lg text-center border-2 border-yellow-200">
                    <div className="text-sm text-gray-600 mb-1">Draw</div>
                    <div className={`text-3xl font-bold ${getResultColor(prediction.prediction.draw)}`}>
                      {prediction.prediction.draw.toFixed(1)}%
                    </div>
                  </div>

                  <div className="bg-blue-50 p-4 rounded-lg text-center border-2 border-blue-200">
                    <div className="text-sm text-gray-600 mb-1">Away Win</div>
                    <div className={`text-3xl font-bold ${getResultColor(prediction.prediction.away_win)}`}>
                      {prediction.prediction.away_win.toFixed(1)}%
                    </div>
                  </div>
                </div>

                {/* Advanced Statistics */}
                {prediction.statistics && (
                  <div className="grid md:grid-cols-2 gap-4">
                    <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-lg p-5 border-2 border-green-200">
                      <h4 className="font-bold text-gray-800 mb-3 flex items-center">
                        <Trophy className="w-5 h-5 mr-2 text-green-600" />
                        {getTeamName(homeTeam)} - Advanced Stats
                      </h4>
                      <div className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-gray-600">ELO Rating:</span>
                          <span className="font-bold text-green-700">{prediction.statistics.home.elo.toFixed(0)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Form Score:</span>
                          <span className="font-bold">{(prediction.statistics.home.form_score * 100).toFixed(0)}%</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Win Rate:</span>
                          <span className="font-bold">{prediction.statistics.home.win_rate.toFixed(1)}%</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Goals/Game:</span>
                          <span className="font-bold">{prediction.statistics.home.goals_per_game.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Home Advantage:</span>
                          <span className="font-bold">{prediction.statistics.home.home_advantage.toFixed(1)}%</span>
                        </div>
                      </div>
                    </div>

                    <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-lg p-5 border-2 border-blue-200">
                      <h4 className="font-bold text-gray-800 mb-3 flex items-center">
                        <Trophy className="w-5 h-5 mr-2 text-blue-600" />
                        {getTeamName(awayTeam)} - Advanced Stats
                      </h4>
                      <div className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-gray-600">ELO Rating:</span>
                          <span className="font-bold text-blue-700">{prediction.statistics.away.elo.toFixed(0)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Form Score:</span>
                          <span className="font-bold">{(prediction.statistics.away.form_score * 100).toFixed(0)}%</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Win Rate:</span>
                          <span className="font-bold">{prediction.statistics.away.win_rate.toFixed(1)}%</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Goals/Game:</span>
                          <span className="font-bold">{prediction.statistics.away.goals_per_game.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Away Performance:</span>
                          <span className="font-bold">{prediction.statistics.away.away_performance.toFixed(1)}%</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* Feature Importance */}
                {prediction.feature_importance && Object.keys(prediction.feature_importance).length > 0 && (
                  <div className="bg-purple-50 rounded-lg p-5 border-2 border-purple-200">
                    <h4 className="font-bold text-gray-800 mb-3 flex items-center">
                      <BarChart3 className="w-5 h-5 mr-2 text-purple-600" />
                      Most Important Factors (ML Analysis)
                    </h4>
                    <div className="space-y-2">
                      {Object.entries(prediction.feature_importance).map(([feature, importance], idx) => (
                        <div key={idx} className="flex items-center gap-3">
                          <span className="text-sm text-gray-700 w-48">{feature.replace(/_/g, ' ')}</span>
                          <div className="flex-1 bg-gray-200 rounded-full h-2">
                            <div 
                              className="bg-purple-600 h-2 rounded-full transition-all duration-500"
                              style={{ width: `${(importance * 100).toFixed(1)}%` }}
                            />
                          </div>
                          <span className="text-xs font-semibold text-purple-700 w-12 text-right">
                            {(importance * 100).toFixed(1)}%
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Key Factors */}
                <div className="bg-gray-50 rounded-lg p-6">
                  <h3 className="text-xl font-bold text-gray-800 mb-4 flex items-center">
                    <Activity className="mr-2" />
                    AI Analysis & Key Factors
                  </h3>
                  
                  <div>
                    <h4 className="font-semibold text-gray-700 mb-2 flex items-center">
                      <Users className="w-4 h-4 mr-2" />
                      Key Insights:
                    </h4>
                    <ul className="space-y-2">
                      {prediction.key_factors && prediction.key_factors.map((factor, idx) => (
                        <li key={idx} className="text-sm text-gray-600 flex items-start">
                          <span className="text-indigo-500 mr-2 mt-1">•</span>
                          <span>{factor}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="bg-gradient-to-r from-purple-50 to-indigo-50 border-2 border-purple-200 rounded-lg p-4">
                  <p className="text-sm text-gray-800">
                    <strong>🤖 Prediction Method:</strong> {prediction.prediction.method === 'ml_ensemble' 
                      ? `Machine Learning Ensemble using ${prediction.prediction.models_used?.join(' + ') || 'trained models'}. Predictions are based on ${getSeasonDisplay()} season data including advanced metrics like ELO ratings, form analysis, and historical patterns.`
                      : `Rule-based algorithm using weighted statistical analysis. For ML predictions, train models using train_model.py script.`
                    }
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="text-center text-gray-500 text-sm">
          <p>🤖 AI-Powered Backend: {BACKEND_URL}</p>
          <p className="mt-1">Season: {getSeasonDisplay()} | Python ML Backend with Flask</p>
        </div>
      </div>
    </div>
  );
};

export default SportsPredictor;