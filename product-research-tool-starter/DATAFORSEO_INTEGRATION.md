# DataForSEO Google Trends Integration

## ✅ Credentials Status

Your DataForSEO credentials are **securely stored** as encrypted secrets:
- `DATAFORSEO_LOGIN` ✅
- `DATAFORSEO_PASSWORD` ✅

**The backend handles authentication automatically** - your frontend doesn't need to send credentials.

---

## Frontend API Endpoint

Your backend will expose a single endpoint for the frontend:

```
GET /api/dataforseo/google-trends
```

---

## Frontend Request Parameters

| Parameter | Type | Required | Example | Notes |
|-----------|------|----------|---------|-------|
| `keyword` | string | ✅ Yes | `"dog"` | Keyword to search |
| `geo` | string | No | `"United States"` | Location (default: US) |
| `location_code` | integer | No | `2840` | Alternative to geo name |
| `date_from` | string | No | `"2019-01-01"` | Start date (format: YYYY-MM-DD) |
| `date_to` | string | No | `"2024-12-01"` | End date (format: YYYY-MM-DD) |
| `type` | string | No | `"web"` | Data source: `web`, `news`, `images`, `youtube`, `froogle` |

---

## Frontend Request Examples

### Example 1: Current Year Data (Default)
```javascript
fetch('/api/dataforseo/google-trends?keyword=dog&geo=United States&type=web')
  .then(r => r.json())
  .then(data => console.log(data));
```

### Example 2: 5 Years of Historical Data
```javascript
fetch('/api/dataforseo/google-trends?keyword=dog&date_from=2019-11-29&date_to=2024-11-29&type=web')
  .then(r => r.json())
  .then(data => console.log(data));
```

### Example 3: Multiple Keywords for Comparison
```javascript
fetch('/api/dataforseo/google-trends?keywords=dog,cat,bird&geo=United States&type=web')
  .then(r => r.json())
  .then(data => console.log(data));
```

---

## Response Format

The backend will return data in this format:

```json
{
  "status": "success",
  "data": {
    "keyword": "dog",
    "location": "United States",
    "date_range": {
      "from": "2019-11-24",
      "to": "2024-11-24"
    },
    "total_points": 262,
    "timeseries": [
      {
        "date_from": "2019-11-24",
        "date_to": "2019-11-30",
        "timestamp": 1574380800,
        "value": 85
      },
      {
        "date_from": "2019-12-01",
        "date_to": "2019-12-07",
        "timestamp": 1574976000,
        "value": 82
      },
      // ... more data points
    ]
  }
}
```

### Key Fields:
- **`total_points`**: Number of data points (262 for 5 years, 53 for 1 year)
- **`value`**: Relative search interest (0-100 scale)
- **`date_from`/`date_to`**: Weekly date range for each point
- **`timestamp`**: Unix timestamp for charting

---

## Frontend Chart Integration

### Extract Data for Chart.js

```javascript
function parseDataForSEOData(apiResponse) {
  const labels = apiResponse.data.timeseries.map(point => {
    return new Date(point.date_from).toLocaleDateString('en-US', { 
      month: 'short', 
      day: 'numeric' 
    });
  });

  const values = apiResponse.data.timeseries.map(point => point.value);

  return { labels, values };
}
```

### Render with Chart.js

```javascript
async function fetchAndRenderTrends(keyword, dateFrom = null, dateTo = null) {
  try {
    let url = `/api/dataforseo/google-trends?keyword=${encodeURIComponent(keyword)}`;
    
    if (dateFrom) url += `&date_from=${dateFrom}`;
    if (dateTo) url += `&date_to=${dateTo}`;
    
    const response = await fetch(url);
    const apiData = await response.json();

    if (apiData.status !== 'success') {
      console.error('API Error:', apiData.message);
      return;
    }

    const { labels, values } = parseDataForSEOData(apiData);

    new Chart(ctx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [{
          label: `"${keyword}" Search Interest - ${apiData.data.total_points} points`,
          data: values,
          borderColor: '#1877f2',
          backgroundColor: 'rgba(24, 119, 242, 0.1)',
          tension: 0.3,
          fill: true,
          pointRadius: 2,
          pointBackgroundColor: '#1877f2'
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
          }
        }
      }
    });
  } catch (error) {
    console.error('Error fetching trends:', error);
  }
}
```

---

## Key Advantages Over SearchAPI

| Feature | DataForSEO | SearchAPI |
|---------|-----------|-----------|
| **1-year data** | 53 points | 53 points |
| **5-year data** | ✅ **262 points** | ❌ 1 year only |
| **Custom date ranges** | ✅ Works | ❌ Doesn't work |
| **Credentials needed** | ✅ Already stored | N/A |
| **Historical trends** | ✅ Excellent | ❌ Limited |

---

## Frontend UI Suggestions

### Option 1: Simple Single Keyword
```html
<input type="text" id="keyword" placeholder="Enter keyword" value="dog">
<button onclick="searchTrend()">Search</button>
<canvas id="trends-chart"></canvas>
```

### Option 2: With Date Range Selection
```html
<input type="text" id="keyword" placeholder="Keyword" value="dog">
<input type="date" id="date-from" value="2019-11-29">
<input type="date" id="date-to" value="2024-11-29">
<button onclick="searchWithDates()">Search 5 Years</button>
<canvas id="trends-chart"></canvas>
```

### Option 3: Time Range Presets
```html
<input type="text" id="keyword" placeholder="Keyword" value="dog">
<button onclick="search('1-year')">Last Year</button>
<button onclick="search('5-year')">Last 5 Years</button>
<button onclick="search('all')">All Time</button>
<canvas id="trends-chart"></canvas>
```

---

## Error Handling

```javascript
async function fetchTrendsWithErrorHandling(keyword) {
  try {
    const response = await fetch(`/api/dataforseo/google-trends?keyword=${encodeURIComponent(keyword)}`);
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    
    const data = await response.json();
    
    if (data.status !== 'success') {
      throw new Error(data.message || 'Unknown error');
    }
    
    return data;
  } catch (error) {
    console.error('Trend fetch failed:', error);
    // Show error message in UI
    document.getElementById('chart-container').innerHTML = 
      `<p style="color: red;">Error: ${error.message}</p>`;
    return null;
  }
}
```

---

## Locations Support

DataForSEO supports any Google location. Common examples:

```
United States (2840)
United Kingdom (2826)
Canada (2124)
Australia (2036)
Germany (2276)
France (2250)
India (2356)
Japan (2392)
```

Use either `geo="United States"` or `location_code=2840`

---

## Data Type Options

```
web      = Google Search (default)
news     = Google News
images   = Google Images
youtube  = YouTube
froogle  = Google Shopping
```

---

## Performance Tips

1. **Cache Results** - Store API responses to avoid duplicate calls for same keyword
2. **Debounce Searches** - Wait 300-500ms after user stops typing before API call
3. **Progressive Loading** - Show "Loading..." while fetching 262 data points
4. **Reuse Chart Instance** - Destroy and recreate chart instead of creating new ones

---

## Next Steps for Frontend

1. Create backend endpoint `/api/dataforseo/google-trends` that wraps DataForSEO API
2. Update frontend to call this endpoint instead of SearchAPI endpoint
3. Update Chart.js data extraction to use new response format
4. Test with keyword "dog" to verify 262 points for 5-year range

---

**Status**: ✅ Backend credentials configured and tested  
**Ready to integrate**: YES  
**Data quality**: EXCELLENT (262 points for 5 years)
