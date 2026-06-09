# 🎰 Lottery Prediction UI

A modern FastAPI + React web application for visualizing lottery predictions with beautiful UI components, historical comparison, and statistical analysis.

## 🌟 Features

- **Dual View Modes**: Toggle between elegant card view with lottery balls and traditional table view
- **Predictions Display**: View top predicted winning combinations ranked by distance score
- **Historical Tracking**: Browse and compare different prediction runs from history
- **Statistics Dashboard**: Analyze number frequency from historical lottery draws
- **Prediction Comparison**: Compare predictions against actual lottery results
- **Responsive Design**: Works seamlessly on desktop, tablet, and mobile devices
- **Real-time API**: FastAPI backend with automatic CORS support for local development

## 📦 Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **Pandas** - Data manipulation and CSV parsing
- **Uvicorn** - ASGI server

### Frontend
- **React 18** - UI library
- **Vite** - Fast build tool and dev server
- **Tailwind CSS** - Utility-first CSS framework
- **Recharts** - React charting library
- **Axios** - HTTP client

## 🚀 Quick Start

### Option 1: Windows (Automated)
```bash
start-dev.bat
```

### Option 2: macOS/Linux (Automated)
```bash
chmod +x start-dev.sh
./start-dev.sh
```

### Option 3: Manual Setup

#### Backend
```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start FastAPI server
uvicorn app.main:app --reload
```

Backend will start on `http://localhost:8000`

#### Frontend
```bash
# In a new terminal, navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

Frontend will start on `http://localhost:3000`

## 📚 API Endpoints

### Predictions
- `GET /api/predictions/latest` - Get latest predictions
- `GET /api/predictions/{filename}` - Get predictions from specific file
- `GET /api/predictions/history` - Get list of all prediction runs

### Statistics
- `GET /api/statistics` - Get number frequency statistics

### Comparison
- `GET /api/comparison` - Compare predictions with actual results

### Health
- `GET /api/health` - Check API status

### Documentation
- `GET /docs` - Interactive API documentation (Swagger UI)
- `GET /openapi.json` - OpenAPI schema

## 📁 Project Structure

```
my_lottery_model/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI application
│   │   ├── models.py            # Pydantic data models
│   │   └── data_parser.py       # CSV parsing utilities
│   ├── requirements.txt
│   ├── .gitignore
│   └── venv/                    # Virtual environment (created)
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── LotteryBall.jsx           # Visual lottery ball component
│   │   │   ├── PredictionCard.jsx        # Card view for predictions
│   │   │   ├── PredictionTable.jsx       # Table view for predictions
│   │   │   └── StatisticsChart.jsx       # Charts component
│   │   ├── pages/
│   │   │   ├── PredictionsPage.jsx       # Main predictions page
│   │   │   ├── StatisticsPage.jsx        # Statistics dashboard
│   │   │   └── HistoryPage.jsx           # Comparison history
│   │   ├── services/
│   │   │   └── api.js                    # API client
│   │   ├── App.jsx                       # Main app component
│   │   ├── main.jsx                      # Entry point
│   │   └── index.css                     # Global styles
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   ├── .gitignore
│   └── node_modules/                     # Dependencies (created)
│
├── start-dev.sh                 # macOS/Linux startup script
├── start-dev.bat                # Windows startup script
├── outputs/                     # Prediction output files
├── past-results/                # Historical lottery data
└── README.md
```

## 🎨 UI Pages

### 1. Predictions Page
- **Card View**: Visual representation of lottery numbers with colored balls
- **Table View**: Ranked list of predictions with distance scores
- **History Selector**: Choose different prediction runs to compare
- View toggle between card and table layouts

### 2. Statistics Page
- **Main Numbers Chart**: Bar chart showing frequency of numbers 1-35
- **Bonus Ball Chart**: Separate tracking for bonus numbers
- **Statistics Table**: Detailed frequency and percentage data
- **Summary Stats**: Total draws analyzed and number coverage

### 3. History Page
- **Comparison View**: Side-by-side actual vs. predicted numbers
- **Match Score**: Shows how many numbers matched (0-5)
- **Bonus Indicator**: Whether bonus ball matched
- **Distance Metric**: Shows prediction distance score

## 🔧 Configuration

### API Base URL
By default, the frontend connects to `http://localhost:8000`. To change:

Edit `frontend/src/services/api.js`:
```javascript
const API_BASE_URL = 'http://your-api-url/api';
```

### Tailwind Colors
Customize lottery theme colors in `frontend/tailwind.config.js`:
```javascript
lottery: {
  primary: '#FF6B35',      // Orange
  secondary: '#004E89',    // Navy blue
  accent: '#FFC300',       // Gold
  light: '#F7F7F7',
  dark: '#1a1a1a'
}
```

## 📊 Data Requirements

The application expects the following CSV files:

### Predictions
- `outputs/top_12_predictions.csv` or timestamped `outputs/predictions_*.csv`
- Required columns: `RANK`, `COMBINATION_ID`, `NUMBER_1-5`, `BONUS_BALL`, `FORMATTED_NUMBERS`, `DISTANCE`

### Historical Data
- `outputs/cleaned_lottery_data.csv` (for statistics)
- Required columns: `DATE`, `NUMBER_1-5`, `BONUS_BALL`

### Past Results
- `past-results/*.csv` (for comparison)
- Required columns: `DATE`, `NUMBER_1-5`, `BONUS_BALL`

## 🧪 Testing

### Test Backend API
```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/predictions/latest
curl http://localhost:8000/docs  # Interactive docs
```

### Test Frontend
Navigate to `http://localhost:3000` and verify:
1. Predictions load in card and table views
2. Statistics charts render correctly
3. History comparison displays properly
4. Navigation between pages works smoothly

## 📝 Building for Production

### Frontend Build
```bash
cd frontend
npm run build
```

Creates optimized production build in `frontend/dist/`

### Backend Deployment
Use production ASGI server (e.g., Gunicorn):
```bash
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app
```

## 🤝 Troubleshooting

### Port Already in Use
- **Backend (8000)**: `lsof -i :8000` then `kill -9 <PID>`
- **Frontend (3000)**: `lsof -i :3000` then `kill -9 <PID>`

### API Connection Error
- Ensure backend is running: `http://localhost:8000/docs`
- Check CORS is enabled in `backend/app/main.py`
- Verify frontend API URL in `frontend/src/services/api.js`

### No Data Showing
- Check CSV files exist in `outputs/` and `past-results/` directories
- Verify CSV column names match expected format
- Check browser console (F12) for API errors
- Check backend logs for parsing errors

### Dependency Issues
- Delete `venv/` and `node_modules/` directories
- Recreate virtual environments and reinstall dependencies
- Try `pip install --upgrade pip`

## 📄 License

This project is part of the Lottery Prediction Model.

## 💡 Future Enhancements

- [ ] User authentication
- [ ] Prediction export (PDF, Excel)
- [ ] Real-time prediction generation via UI
- [ ] Database backend (instead of CSV files)
- [ ] Advanced filtering and search
- [ ] Prediction confidence intervals
- [ ] Number combination search by draw date
- [ ] Mobile app (React Native)
- [ ] Dark mode theme

## 📞 Support

For issues or questions:
1. Check the troubleshooting section above
2. Review backend logs: `backend/logs/`
3. Check browser console for frontend errors (F12)
4. Verify data files are properly formatted

---

**Built with ❤️ for lottery prediction enthusiasts**
