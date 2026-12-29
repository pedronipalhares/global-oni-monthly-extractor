import pandas as pd
import requests as rq
import ssl
import sys
import urllib3
import warnings
import logging
import io
from pathlib import Path
from typing import Dict, Any
from import_utils import save_dataset, ensure_datasets_dir

# Offline compatibility. `offline_io` is a top-level package at the repo root;
# we add the parent dir to sys.path so this works when run from extractors/.
# Tolerant to import failure so the extractor still runs without Offline.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from offline_io import track_run, record_series  # noqa: E402
OFFLINE_ENABLED = True

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Suppress warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.filterwarnings("ignore")

# ensure_datasets_dir is now imported from import_utils

class TLSAdapter(rq.adapters.HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context()
        ctx.check_hostname=True
        ctx.verify_mode = ssl.CERT_REQUIRED
        kwargs['ssl_context'] = ctx
        return super(TLSAdapter, self).init_poolmanager(*args, **kwargs)

class GlobalONIMonthlyExtractor:
    def __init__(self):
        self.url = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/detrend.nino34.ascii.txt"
        self.filename = 'GLOBAL_CLIMATE_ONI_MONTHLY'
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/89.0.4389.82 Safari/537.36"
        }
        
        # Setup session with TLS adapter
        self.session = rq.session()
        self.session.mount('https://', TLSAdapter())
    
    def _fetch_data(self) -> str:
        """Fetch data from the URL"""
        try:
            response = self.session.get(
                self.url, 
                headers=self.headers, 
                verify=True, 
                timeout=30
            )
            response.raise_for_status()
            return response.text
        except rq.exceptions.RequestException as e:
            logger.error(f"Error fetching data from URL: {str(e)}")
            raise
    
    def _process_data(self, raw_data: str) -> pd.DataFrame:
        """Process the raw data into a DataFrame"""
        try:
            # Read the data
            df = pd.read_csv(io.StringIO(raw_data), encoding='latin1')
            
            # Split the column and set new column names
            df = df[' YR   MON  TOTAL ClimAdjust ANOM '].str.split('  ', expand=True)
            df.columns = ['Year', 'Month', 'Total', 'ClimAdj', 'ONI', 'Delete']
            
            # Clean up and convert data
            df = df.drop(['Delete'], axis=1)
            df['Total'] = df['Total'].str.replace(' ', '').astype(float)
            df['ClimAdj'] = df['ClimAdj'].str.replace(' ', '').astype(float)
            
            # Calculate NOAA values
            df['NOAA'] = df['Total'] - df['ClimAdj']
            
            # Calculate El Niño and La Niña values
            df['ONI_El_Nino'] = 0
            df.loc[df['NOAA'] > 0, 'ONI_El_Nino'] = df.loc[df['NOAA'] > 0, 'NOAA']
            
            df['ONI_La_Nina'] = 0
            df.loc[df['NOAA'] < 0, 'ONI_La_Nina'] = df.loc[df['NOAA'] < 0, 'NOAA']
            
            # Create date column
            df['Date'] = pd.to_datetime(dict(year=df.Year, month=df.Month, day=1))
            
            return df
            
        except Exception as e:
            logger.error(f"Error processing data: {str(e)}")
            raise
    
    def _save_data(self, df: pd.DataFrame) -> None:
        """Save the DataFrame to a CSV file"""
        try:
            output_dir = ensure_datasets_dir()
            output_path = output_dir / f"{self.filename}.csv"
            save_dataset(df, output_path, index=False)
            logger.info(f"Data saved to {output_path}")
        except Exception as e:
            logger.error(f"Error saving data: {str(e)}")
            raise
    
    def extract(self) -> pd.DataFrame:
        """Main method to extract and process data"""
        try:
            logger.info("Starting Global ONI Monthly data extraction")
            
            # Fetch data
            raw_data = self._fetch_data()
            
            # Process data
            df = self._process_data(raw_data)
            
            # Save data
            self._save_data(df)
            
            logger.info(f"Successfully extracted data up to {df.Date.max()}")
            return df
            
        except Exception as e:
            logger.error(f"Failed to extract Global ONI Monthly data: {str(e)}")
            raise

def run():
    """Entry point for the extractor"""
    with track_run("global_oni_monthly") as stats:
        try:
            extractor = GlobalONIMonthlyExtractor()
            df = extractor.extract()

            # Offline compatibility: melt the wide metric columns (Total, ClimAdj,
            # ONI, NOAA, ONI_El_Nino, ONI_La_Nina) into long format keyed by
            # Date + dims.metric. Single series_id matching the CSV filename.
            metric_cols = [c for c in ["Total", "ClimAdj", "ONI", "NOAA",
                                        "ONI_El_Nino", "ONI_La_Nina"] if c in df.columns]
            long = (
                df[["Date", *metric_cols]]
                .melt(id_vars=["Date"], value_vars=metric_cols,
                      var_name="metric", value_name="value")
                .dropna(subset=["value"])
                .assign(value=lambda d: pd.to_numeric(d["value"], errors="coerce"))
                .dropna(subset=["value"])
                .assign(dims=lambda d: d["metric"].map(lambda m: {"metric": m}))
                .rename(columns={"Date": "date"})
                [["date", "value", "dims"]]
            )
            result = record_series(long, series_id="GLOBAL_CLIMATE_ONI_MONTHLY",
                                   run_id=stats["run_id"])
            stats["rows_written"] += result.rows_written
            stats["rows_added"]   += result.rows_added
            stats["rows_revised"] += result.rows_revised

            logger.info(
                f"Latest data point: {df.Date.max()}. Compatibility hook: processed "
                f"{result.rows_written}, added {result.rows_added}, "
                f"revised {result.rows_revised}"
            )
            return df

        except Exception as e:
            logger.error(f"Error running Global ONI Monthly extractor: {str(e)}")
            raise

if __name__ == "__main__":
    run() 