// Backend Server (Node.js + Express)
// Run this with: node backend-server.js

const express = require('express');
const cors = require('cors');
const fetch = require('node-fetch');

const app = express();
const PORT = 3001;

// Your API key
const API_KEY = '6b78943690d84d459df7c01869b9a32e';
const API_HOST = 'v3.football.api-sports.io';

// Enable CORS for your frontend
app.use(cors());
app.use(express.json());

// Proxy endpoint for API-Football
app.get('/api/*', async (req, res) => {
  try {
    // Extract the path after /api/
    const apiPath = req.originalUrl.replace('/api/', '');
    const apiUrl = `https://${API_HOST}/${apiPath}`;
    
    console.log('Proxying request to:', apiUrl);
    
    const response = await fetch(apiUrl, {
      method: 'GET',
      headers: {
        'x-rapidapi-key': API_KEY,
        'x-rapidapi-host': API_HOST
      }
    });
    
    const data = await response.json();
    
    res.status(response.status).json(data);
  } catch (error) {
    console.error('Proxy error:', error);
    res.status(500).json({ error: 'Failed to fetch from API' });
  }
});

app.listen(PORT, () => {
  console.log(`✓ Proxy server running on http://localhost:${PORT}`);
  console.log(`✓ Ready to proxy API-Football requests`);
});