# Google Trends API Integration Prompt

## Overview
This is a complete guide to integrate your beautiful Google Trends API with your frontend. The API provides real-time search interest data with timeseries visualization powered by Chart.js.

## API Endpoint

```
GET /api/google-trends/timeseries
```

## Required Parameters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `keyword` | string | Search term to track | `"winter"` |
| `geo` | string | Country code (US, GB, CA, AU, DE, FR) | `"US"` |
| `time_range` | string | Time period for data | `"today 1-m"`, `"today 12-m"` |
| `category` | integer | Google Trends category ID | `12` (Arts & Entertainment) |

## Category IDs Reference

```javascript
{
  0: "All categories",
  1: "Arts & Entertainment",
  2: "Automotive",
  3: "Business & Industrial",
  4: "Computers & Electronics",
  5: "Finance",
  6: "Food & Drink",
  7: "Gaming",
  8: "Health & Fitness",
  9: "Hobbies & Leisure",
  10: "Home & Garden",
  11: "Internet & Telecom",
  12: "Arts & Entertainment",
  13: "Jobs & Education",
  14: "Law & Government",
  15: "News & Events",
  16: "Online Communities",
  17: "People & Society",
  18: "Pets & Animals",
  19: "Real Estate",
  20: "Reference",
  21: "Science",
  22: "Shopping",
  23: "Sports",
  24: "Travel"
}
```

## Making API Requests from Frontend

### Basic JavaScript Example

```javascript
async function fetchGoogleTrendsData(keyword, country, timeRange, category) {
  try {
    const url = `/api/google-trends/timeseries?keyword=${encodeURIComponent(keyword)}&geo=${country}&time_range=${encodeURIComponent(timeRange)}&category=${category}`;
    
    const response = await fetch(url);
    const data = await response.json();
    
    if (data.status === 'success') {
      console.log('Trend data:', data.data);
      return data.data;
    } else {
      console.error('API Error:', data.message);
      return null;
    }
  } catch (error) {
    console.error('Fetch error:', error);
    return null;
  }
}

// Usage
const trendsData = await fetchGoogleTrendsData('winter', 'US', 'today 12-m', 12);
```

### React Hook Example

```javascript
import { useState } from 'react';

function GoogleTrendsChart() {
  const [trendsData, setTrendsData] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSearch = async (keyword, country, timeRange, category) => {
    setLoading(true);
    try {
      const url = `/api/google-trends/timeseries?keyword=${encodeURIComponent(keyword)}&geo=${country}&time_range=${encodeURIComponent(timeRange)}&category=${category}`;
      const response = await fetch(url);
      const data = await response.json();
      
      if (data.status === 'success') {
        setTrendsData(data.data);
      }
    } catch (error) {
      console.error('Error:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <button onClick={() => handleSearch('winter', 'US', 'today 12-m', 12)}>
        Search Trends
      </button>
      {loading && <p>Loading...</p>}
      {trendsData && <TrendsChart data={trendsData} />}
    </div>
  );
}
```

## Response Format

```json
{
  "status": "success",
  "data": [
    {
      "date": "Nov 2024 – Dec 2024",
      "values": [
        {
          "extracted_value": 68
        }
      ]
    },
    {
      "date": "Dec 2024 – Jan 2025",
      "values": [
        {
          "extracted_value": 100
        }
      ]
    }
  ]
}
```

## Extracting Data for Chart.js

```javascript
function parseGoogleTrendsData(apiResponse) {
  const labels = apiResponse.data.map(d => {
    if (d.date) {
      // Extract start date from range
      return d.date.replace(/\u2009/g, ' ').split(' – ')[0].trim();
    }
    return '';
  });

  const values = apiResponse.data.map(d => {
    if (d.values && d.values.length > 0) {
      return parseInt(d.values[0].extracted_value) || 0;
    }
    return 0;
  });

  return { labels, values };
}
```

## Rendering with Chart.js

```javascript
function renderTrendChart(keyword, timeseriesData) {
  const canvas = document.getElementById('trends-chart');
  const ctx = canvas.getContext('2d');

  const { labels, values } = parseGoogleTrendsData({ data: timeseriesData });

  new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: `"${keyword}" Search Interest`,
        data: values,
        borderColor: '#1877f2',
        backgroundColor: 'rgba(24, 119, 242, 0.1)',
        tension: 0.3,
        fill: true,
        pointRadius: 3,
        pointBackgroundColor: '#1877f2',
        pointBorderColor: '#fff',
        pointBorderWidth: 2
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: 'index',
        intersect: false
      },
      scales: {
        y: {
          beginAtZero: true,
          max: 100
        },
        x: {
          grid: {
            display: false
          }
        }
      }
    }
  });
}
```

## Time Range Values

```
"today 1-d"     → Last 24 hours
"today 1-w"     → Last 7 days
"today 1-m"     → Last 30 days
"today 3-m"     → Last 90 days
"today 12-m"    → Last 12 months
"all"           → All time
```

## Hover Interaction

The chart uses **vertical index mode** for smooth hovering:
- Move your mouse left/right across the graph
- The tooltip shows the nearest data point above your cursor
- No need to hover exactly on the dots

## Error Handling

```javascript
async function fetchWithErrorHandling(keyword, geo, timeRange, category) {
  try {
    const response = await fetch(
      `/api/google-trends/timeseries?keyword=${encodeURIComponent(keyword)}&geo=${geo}&time_range=${encodeURIComponent(timeRange)}&category=${category}`
    );
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    
    const data = await response.json();
    
    if (data.status !== 'success') {
      throw new Error(data.message || 'Unknown error');
    }
    
    return data.data;
  } catch (error) {
    console.error('Trend fetch failed:', error);
    // Handle error gracefully in UI
    return null;
  }
}
```

## Best Practices

✅ **DO:**
- Use `encodeURIComponent()` for keyword and time_range parameters
- Cache results to avoid duplicate API calls
- Implement error boundaries in React
- Show loading states while fetching

❌ **DON'T:**
- Make requests on every keystroke (add debounce)
- Hardcode API URLs - use relative paths
- Forget to encode special characters in parameters
- Ignore API errors silently

## Performance Tips

1. **Debounce searches** - Wait 300-500ms after user stops typing
2. **Lazy load charts** - Only render when data is ready
3. **Reuse chart instances** - Destroy and recreate instead of creating new ones
4. **Cache API responses** - Store results for the same keyword+geo+timerange

## Example: Complete Integration

```javascript
let searchTimeout;
let cachedResults = {};

async function searchTrends() {
  const keyword = document.getElementById('keyword-input').value;
  const country = document.getElementById('country-select').value;
  const timeRange = document.getElementById('time-range-select').value;
  const category = document.getElementById('category-select').value;

  const cacheKey = `${keyword}-${country}-${timeRange}-${category}`;
  
  if (cachedResults[cacheKey]) {
    renderTrendChart(keyword, cachedResults[cacheKey]);
    return;
  }

  document.getElementById('chart-container').innerHTML = '<p>Loading...</p>';

  try {
    const url = `/api/google-trends/timeseries?keyword=${encodeURIComponent(keyword)}&geo=${country}&time_range=${encodeURIComponent(timeRange)}&category=${category}`;
    const response = await fetch(url);
    const data = await response.json();

    if (data.status === 'success') {
      cachedResults[cacheKey] = data.data;
      renderTrendChart(keyword, data.data);
    } else {
      document.getElementById('chart-container').innerHTML = `<p style="color: red;">Error: ${data.message}</p>`;
    }
  } catch (error) {
    document.getElementById('chart-container').innerHTML = `<p style="color: red;">Failed to fetch trends: ${error.message}</p>`;
  }
}

// Debounce search
document.getElementById('search-btn').addEventListener('click', () => {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(searchTrends, 300);
});
```

---

**Status:** ✅ API is production-ready and fully functional
**Last Updated:** November 28, 2025
