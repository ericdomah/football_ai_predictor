import React, { useState, useEffect } from 'react';
import { TrendingUp, Activity, Target, Search, AlertCircle, Trophy, Users, RefreshCw, CheckCircle, Calendar } from 'lucide-react';

const SportsPredictor = () => {
  const [leagues, setLeagues] = useState([]);
  const [selectedLeague, setSelectedLeague] = useState('');
  const [teams, setTeams] = useState([]);
  const [homeTeam, setHomeTeam] = useState('');
  const [awayTeam, setAwayTeam] = useState('');
  const [homeTeamStats, setHomeTeamStats] = useState(null);
  const [awayTeamStats, setAwayTeamStats] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [apiStatus, setApiStatus] = useState('');
  const [apiTested, setApiTested] = useState(false);
  const [currentSeason, setCurrentSeason] = useState('2024');

  // Backend proxy URL - CHANGE THIS to your backend URL
  const BACKEND_URL = 'http://localhost:3001/api';

  // Automatically determine the current season
  const getCurrentSeason = () => {
    const now = new Date();
    const year = now.getFullYear();
    const month = now.getMonth() + 1; // 0-indexed, so add 1
    
    // Most European leagues start in August and end in May
    // If current month is June, July, or early August, use previous year
    // Otherwise use current year
    if (month >= 1 && month <= 7) {
      // Jan-July: We're in the second half of the season (e.g., 2024-2025 season)
      return `${year - 1}`;
    } else {
      // Aug-Dec: We're in the first half of the season (e.g., 2024-2025 season)
      return `${year}`;
    }
  };

  useEffect(() => {
    const season = getCurrentSeason();
    setCurrentSeason(season);
    console.log(`Using season: ${season}`);
    fetchPopularLeagues();
  }, []);

  // Test API connection through backend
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
      } else {
        setApiStatus('✗ API connection failed. Check your API key.');
        setApiTested(false);
      }
    } catch (err) {
      setApiStatus(`✗ Connection Error: ${err.message}. Make sure backend server is running on port 3001`);
      setApiTested(false);
      console.error('API Test Error:', err);
    }
  };

  const fetchPopularLeagues = async () => {
    setLoading(true);
    try {
      const popularLeagues = [
        { id: 39, name: 'Premier League', country: 'England', season: '2024' },
        { id: 140, name: 'La Liga', country: 'Spain', season: '2024' },
        { id: 135, name: 'Serie A', country: 'Italy', season: '2024' },
        { id: 78, name: 'Bundesliga', country: 'Germany', season: '2024' },
        { id: 61, name: 'Ligue 1', country: 'France', season: '2024' },
        { id: 2, name: 'UEFA Champions League', country: 'Europe', season: '2024' },
        { id: 3, name: 'UEFA Europa League', country: 'Europe', season: '2024' },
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
      console.log(`Fetching teams for league: ${leagueId}, season: ${currentSeason}`);
      
      const response = await fetch(
        `${BACKEND_URL}/teams?league=${leagueId}&season=${currentSeason}`
      );

      console.log('Response Status:', response.status);

      const data = await response.json();
      console.log('API Response Data:', data);

      if (!response.ok) {
        if (response.status === 401) {
          throw new Error('❌ Invalid API Key. Check backend configuration.');
        } else if (response.status === 429) {
          throw new Error('⏳ API rate limit exceeded. Please wait and try again.');
        } else if (response.status === 499) {
          throw new Error('📊 Daily API request limit reached. Resets at midnight UTC.');
        } else {
          throw new Error(data.message || `API Error: ${response.status}`);
        }
      }
      
      if (data.response && data.response.length > 0) {
        setTeams(data.response);
        setError('');
        console.log(`✓ Successfully loaded ${data.response.length} teams for ${currentSeason} season`);
      } else {
        setError(`⚠️ No teams found for this league in ${currentSeason} season. The season may not have started yet or data is unavailable.`);
      }
      
      setLoading(false);
    } catch (err) {
      console.error('Fetch Teams Error:', err);
      setError(err.message || 'Failed to fetch teams. Make sure backend server is running.');
      setLoading(false);
    }
  };

  const fetchTeamStats = async (teamId, season = null) => {
    const seasonToUse = season || currentSeason;
    try {
      console.log(`Fetching stats for team: ${teamId}, league: ${selectedLeague}, season: ${seasonToUse}`);
      
      const response = await fetch(
        `${BACKEND_URL}/teams/statistics?league=${selectedLeague}&season=${seasonToUse}&team=${teamId}`
      );

      if (!response.ok) {
        console.warn(`Failed to fetch stats for team ${teamId} in ${seasonToUse}:`, response.status);
        return null;
      }
      
      const data = await response.json();
      console.log(`✓ Team ${teamId} stats loaded for ${seasonToUse} season`);
      return data.response;
    } catch (err) {
      console.error('Error fetching team stats:', err);
      return null;
    }
  };

  const fetchH2HStats = async (team1Id, team2Id) => {
    try {
      console.log(`Fetching H2H for: ${team1Id} vs ${team2Id}`);
      
      const response = await fetch(
        `${BACKEND_URL}/fixtures/headtohead?h2h=${team1Id}-${team2Id}&last=10`
      );

      if (!response.ok) {
        console.warn('Failed to fetch H2H:', response.status);
        return [];
      }
      
      const data = await response.json();
      console.log('✓ H2H data loaded:', data.response?.length || 0, 'matches');
      return data.response || [];
    } catch (err) {
      console.error('Error fetching H2H:', err);
      return [];
    }
  };

  const calculateAIPrediction = (homeStats, awayStats, h2hData) => {
    const homeForm = homeStats?.form || '';
    const awayForm = awayStats?.form || '';
    
    const homeWins = homeStats?.fixtures?.wins?.total || 0;
    const homeDraws = homeStats?.fixtures?.draws?.total || 0;
    const homeLosses = homeStats?.fixtures?.loses?.total || 0;
    const homePlayed = homeStats?.fixtures?.played?.total || 1;
    
    const awayWins = awayStats?.fixtures?.wins?.total || 0;
    const awayDraws = awayStats?.fixtures?.draws?.total || 0;
    const awayLosses = awayStats?.fixtures?.loses?.total || 0;
    const awayPlayed = awayStats?.fixtures?.played?.total || 1;
    
    const homeAtHome = homeStats?.fixtures?.wins?.home || 0;
    const awayAtAway = awayStats?.fixtures?.wins?.away || 0;
    
    const homeGoalsFor = homeStats?.goals?.for?.total?.total || 0;
    const homeGoalsAgainst = homeStats?.goals?.against?.total?.total || 0;
    const awayGoalsFor = awayStats?.goals?.for?.total?.total || 0;
    const awayGoalsAgainst = awayStats?.goals?.against?.total?.total || 0;

    const calculateFormScore = (form) => {
      if (!form) return 0;
      return form.split('').reduce((score, result) => {
        if (result === 'W') return score + 3;
        if (result === 'D') return score + 1;
        return score;
      }, 0) / (form.length * 3);
    };

    const homeFormScore = calculateFormScore(homeForm);
    const awayFormScore = calculateFormScore(awayForm);

    const homeWinRate = homeWins / homePlayed;
    const awayWinRate = awayWins / awayPlayed;
    
    const homeGoalDiff = (homeGoalsFor - homeGoalsAgainst) / homePlayed;
    const awayGoalDiff = (awayGoalsFor - awayGoalsAgainst) / awayPlayed;
    
    const homeAttackStrength = homeGoalsFor / homePlayed;
    const awayAttackStrength = awayGoalsFor / awayPlayed;
    
    const homeDefenseStrength = Math.max(0, 1 - (homeGoalsAgainst / homePlayed / 3));
    const awayDefenseStrength = Math.max(0, 1 - (awayGoalsAgainst / awayPlayed / 3));

    const homeScore = (
      homeWinRate * 0.20 +
      homeFormScore * 0.25 +
      (homeAtHome / Math.max(homePlayed / 2, 1)) * 0.20 +
      Math.min(Math.max(homeGoalDiff / 2, 0), 1) * 0.15 +
      Math.min(homeAttackStrength / 3, 1) * 0.10 +
      homeDefenseStrength * 0.10
    );

    const awayScore = (
      awayWinRate * 0.20 +
      awayFormScore * 0.25 +
      (awayAtAway / Math.max(awayPlayed / 2, 1)) * 0.15 +
      Math.min(Math.max(awayGoalDiff / 2, 0), 1) * 0.15 +
      Math.min(awayAttackStrength / 3, 1) * 0.10 +
      awayDefenseStrength * 0.15
    );

    let h2hFactor = 0.5;
    if (h2hData && h2hData.length > 0) {
      const recentH2H = h2hData.slice(0, 5);
      const homeTeamId = teams.find(t => t.team.id === parseInt(homeTeam))?.team?.id;
      const homeH2HWins = recentH2H.filter(match => {
        return match.teams?.home?.winner === true && match.teams?.home?.id === homeTeamId;
      }).length;
      
      h2hFactor = homeH2HWins / Math.max(recentH2H.length, 1);
    }

    const finalHomeScore = (homeScore * 0.85) + (h2hFactor * 0.15);
    const finalAwayScore = (awayScore * 0.85) + ((1 - h2hFactor) * 0.15);

    const total = finalHomeScore + finalAwayScore + 0.3;
    let homeWinProb = (finalHomeScore / total) * 100;
    let awayWinProb = (finalAwayScore / total) * 100;
    let drawProb = 100 - homeWinProb - awayWinProb;

    homeWinProb = Math.max(5, Math.min(85, homeWinProb));
    awayWinProb = Math.max(5, Math.min(85, awayWinProb));
    drawProb = 100 - homeWinProb - awayWinProb;

    const predictedHomeGoals = Math.round(homeAttackStrength * (1 - awayDefenseStrength) * 2);
    const predictedAwayGoals = Math.round(awayAttackStrength * (1 - homeDefenseStrength) * 2);

    const confidenceFactor = Math.abs(finalHomeScore - finalAwayScore) * 100;
    const confidence = Math.min(95, Math.max(60, 60 + confidenceFactor * 50));

    const keyFactors = [];
    
    if (homeFormScore > awayFormScore + 0.2) {
      keyFactors.push(`Home team has better recent form (${homeForm} vs ${awayForm})`);
    } else if (awayFormScore > homeFormScore + 0.2) {
      keyFactors.push(`Away team has better recent form (${awayForm} vs ${homeForm})`);
    }
    
    if (homeGoalDiff > awayGoalDiff + 0.5) {
      keyFactors.push(`Home team has superior goal difference (+${homeGoalDiff.toFixed(1)} vs +${awayGoalDiff.toFixed(1)})`);
    } else if (awayGoalDiff > homeGoalDiff + 0.5) {
      keyFactors.push(`Away team has superior goal difference (+${awayGoalDiff.toFixed(1)} vs +${homeGoalDiff.toFixed(1)})`);
    }
    
    if (homeWinRate > 0.6) {
      keyFactors.push(`Home team has strong win rate (${(homeWinRate * 100).toFixed(0)}%)`);
    }
    
    if (awayWinRate > 0.6) {
      keyFactors.push(`Away team has strong win rate (${(awayWinRate * 100).toFixed(0)}%)`);
    }

    if (homeAtHome > homePlayed * 0.5) {
      keyFactors.push(`Home team performs well at home (${homeAtHome} home wins)`);
    }

    if (awayAtAway > awayPlayed * 0.4) {
      keyFactors.push(`Away team has strong away record (${awayAtAway} away wins)`);
    }

    if (h2hData && h2hData.length > 0) {
      keyFactors.push(`Analysis includes ${h2hData.length} recent head-to-head matches`);
    }

    if (keyFactors.length === 0) {
      keyFactors.push('Teams are evenly matched based on current statistics');
      keyFactors.push('Home advantage could be decisive');
    }

    return {
      homeWin: homeWinProb,
      draw: drawProb,
      awayWin: awayWinProb,
      predictedScore: `${predictedHomeGoals}-${predictedAwayGoals}`,
      confidence: confidence,
      analysis: {
        homeStrength: finalHomeScore * 100,
        awayStrength: finalAwayScore * 100,
        keyFactors: keyFactors
      }
    };
  };

  const handleLeagueChange = (e) => {
    const leagueId = e.target.value;
    setSelectedLeague(leagueId);
    setPrediction(null);
    setHomeTeamStats(null);
    setAwayTeamStats(null);
    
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
      console.log(`Generating prediction for ${currentSeason} season...`);
      
      // Fetch stats for both teams
      console.log('Fetching home team stats...');
      const homeStats = await fetchTeamStats(homeTeam);
      
      console.log('Fetching away team stats...');
      const awayStats = await fetchTeamStats(awayTeam);

      if (!homeStats || !awayStats) {
        throw new Error('⚠️ Failed to fetch team statistics. Limited data may be available for these teams in the current season.');
      }

      setHomeTeamStats(homeStats);
      setAwayTeamStats(awayStats);

      console.log('Fetching head-to-head data...');
      const h2hData = await fetchH2HStats(homeTeam, awayTeam);

      console.log('Calculating AI prediction...');
      const predictionResult = calculateAIPrediction(homeStats, awayStats, h2hData);
      setPrediction(predictionResult);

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

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 p-4">
      <div className="max-w-6xl mx-auto">
        <div className="bg-white rounded-2xl shadow-2xl p-8 mb-6">
          <div className="text-center mb-8">
            <div className="flex items-center justify-center mb-4">
              <Trophy className="w-12 h-12 text-indigo-600 mr-3" />
              <h1 className="text-4xl font-bold text-gray-800">AI Sports Predictor</h1>
            </div>
            <p className="text-gray-600">Powered by Real-Time Football Data & AI Analysis</p>
            
            {/* Season Display */}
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
                className="w-full bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-400 text-white font-bold py-4 px-6 rounded-lg transition duration-200 flex items-center justify-center"
              >
                {loading ? (
                  <>
                    <Activity className="animate-spin mr-2" />
                    Fetching Data & Analyzing...
                  </>
                ) : (
                  <>
                    <Target className="mr-2" />
                    Generate AI Prediction
                  </>
                )}
              </button>
            )}

            {prediction && (
              <div className="mt-8 space-y-6">
                <div className="bg-gradient-to-r from-indigo-500 to-purple-600 rounded-xl p-6 text-white">
                  <div className="flex items-center justify-between mb-4">
                    <h2 className="text-2xl font-bold">AI Match Prediction</h2>
                    <div className="flex items-center">
                      <TrendingUp className="mr-2" />
                      <span className="text-lg font-semibold">{prediction.confidence.toFixed(0)}% Confidence</span>
                    </div>
                  </div>
                  
                  <div className="text-center">
                    <div className="text-3xl font-bold mb-2">
                      {getTeamName(homeTeam)} vs {getTeamName(awayTeam)}
                    </div>
                    <div className="text-4xl font-bold opacity-90">
                      Predicted: {prediction.predictedScore}
                    </div>
                    <div className="text-sm mt-2 opacity-80">
                      Based on {getSeasonDisplay()} season data
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-4">
                  <div className="bg-green-50 p-4 rounded-lg text-center border-2 border-green-200">
                    <div className="text-sm text-gray-600 mb-1">Home Win</div>
                    <div className={`text-3xl font-bold ${getResultColor(prediction.homeWin)}`}>
                      {prediction.homeWin.toFixed(1)}%
                    </div>
                  </div>

                  <div className="bg-yellow-50 p-4 rounded-lg text-center border-2 border-yellow-200">
                    <div className="text-sm text-gray-600 mb-1">Draw</div>
                    <div className={`text-3xl font-bold ${getResultColor(prediction.draw)}`}>
                      {prediction.draw.toFixed(1)}%
                    </div>
                  </div>

                  <div className="bg-blue-50 p-4 rounded-lg text-center border-2 border-blue-200">
                    <div className="text-sm text-gray-600 mb-1">Away Win</div>
                    <div className={`text-3xl font-bold ${getResultColor(prediction.awayWin)}`}>
                      {prediction.awayWin.toFixed(1)}%
                    </div>
                  </div>
                </div>

                <div className="bg-gray-50 rounded-lg p-6">
                  <h3 className="text-xl font-bold text-gray-800 mb-4 flex items-center">
                    <Activity className="mr-2" />
                    AI Analysis ({getSeasonDisplay()} Season)
                  </h3>
                  
                  <div className="space-y-3 mb-6">
                    <div>
                      <div className="flex justify-between text-sm mb-1">
                        <span className="font-semibold">Home Team Strength</span>
                        <span>{prediction.analysis.homeStrength.toFixed(0)}%</span>
                      </div>
                      <div className="w-full bg-gray-200 rounded-full h-2">
                        <div 
                          className="bg-green-500 h-2 rounded-full transition-all duration-500"
                          style={{ width: `${prediction.analysis.homeStrength}%` }}
                        />
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-sm mb-1">
                        <span className="font-semibold">Away Team Strength</span>
                        <span>{prediction.analysis.awayStrength.toFixed(0)}%</span>
                      </div>
                      <div className="w-full bg-gray-200 rounded-full h-2">
                        <div 
                          className="bg-blue-500 h-2 rounded-full transition-all duration-500"
                          style={{ width: `${prediction.analysis.awayStrength}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  <div>
                    <h4 className="font-semibold text-gray-700 mb-2 flex items-center">
                      <Users className="w-4 h-4 mr-2" />
                      Key Factors:
                    </h4>
                    <ul className="space-y-2">
                      {prediction.analysis.keyFactors.map((factor, idx) => (
                        <li key={idx} className="text-sm text-gray-600 flex items-start">
                          <span className="text-indigo-500 mr-2 mt-1">•</span>
                          <span>{factor}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {homeTeamStats && awayTeamStats && (
                  <div className="grid md:grid-cols-2 gap-4">
                    <div className="bg-white border-2 border-gray-200 rounded-lg p-4">
                      <h4 className="font-bold text-gray-800 mb-3">{getTeamName(homeTeam)} Stats</h4>
                      <div className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-gray-600">Played:</span>
                          <span className="font-semibold">{homeTeamStats.fixtures?.played?.total || 0}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Record:</span>
                          <span className="font-semibold">
                            {homeTeamStats.fixtures?.wins?.total || 0}W-
                            {homeTeamStats.fixtures?.draws?.total || 0}D-
                            {homeTeamStats.fixtures?.loses?.total || 0}L
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Goals:</span>
                          <span className="font-semibold">
                            {homeTeamStats.goals?.for?.total?.total || 0} scored, {homeTeamStats.goals?.against?.total?.total || 0} conceded
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Form:</span>
                          <span className="font-semibold text-green-600">{homeTeamStats.form || 'N/A'}</span>
                        </div>
                      </div>
                    </div>

                    <div className="bg-white border-2 border-gray-200 rounded-lg p-4">
                      <h4 className="font-bold text-gray-800 mb-3">{getTeamName(awayTeam)} Stats</h4>
                      <div className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-gray-600">Played:</span>
                          <span className="font-semibold">{awayTeamStats.fixtures?.played?.total || 0}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Record:</span>
                          <span className="font-semibold">
                            {awayTeamStats.fixtures?.wins?.total || 0}W-
                            {awayTeamStats.fixtures?.draws?.total || 0}D-
                            {awayTeamStats.fixtures?.loses?.total || 0}L
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Goals:</span>
                          <span className="font-semibold">
                            {awayTeamStats.goals?.for?.total?.total || 0} scored, {awayTeamStats.goals?.against?.total?.total || 0} conceded
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Form:</span>
                          <span className="font-semibold text-blue-600">{awayTeamStats.form || 'N/A'}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                  <p className="text-sm text-blue-800">
                    <strong>Note:</strong> Predictions use real-time data from the {getSeasonDisplay()} season including team statistics, form, head-to-head records, and AI analysis.
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="text-center text-gray-500 text-sm">
          <p>Using Backend Proxy: {BACKEND_URL}</p>
          <p className="mt-1">Season: {getSeasonDisplay()} | Make sure backend server is running</p>
        </div>
      </div>
    </div>
  );
};

export default SportsPredictor;