"""
National Weather Service (NWS) API Client for harvesting unstructured weather data.

No API key required - NWS API is free and open.

Functionality:
- Resolve location (city, state or lat/lon) to NWS grid point
- Fetch active weather alerts
- Fetch detailed forecast narratives
- Fetch hourly forecast narratives
- Normalize all data into document schema for embedding
"""

import requests
import hashlib
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import time


class WeatherClient:
    """Client for harvesting weather data from NWS API."""
    
    BASE_URL = "https://api.weather.gov"
    USER_AGENT = "WeatherIntelligenceApp/1.0 (educational project)"
    
    # Known city coordinates for quick testing (can be expanded)
    CITY_COORDS = {
        "chicago, il": (41.8781, -87.6298),
        "austin, tx": (30.2672, -97.7431),
        "new york, ny": (40.7128, -74.0060),
        "san francisco, ca": (37.7749, -122.4194),
        "miami, fl": (25.7617, -80.1918),
        "seattle, wa": (47.6062, -122.3321),
        "denver, co": (39.7392, -104.9903),
        "boston, ma": (42.3601, -71.0589),
    }
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.USER_AGENT,
            'Accept': 'application/geo+json'
        })
    
    def _make_request(self, url: str, max_retries: int = 3) -> Optional[Dict]:
        """Make HTTP request with retry logic and rate limiting."""
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.HTTPError as e:
                if response.status_code == 404:
                    print(f"  ⚠️  Resource not found: {url}")
                    return None
                elif response.status_code == 500:
                    print(f"  ⚠️  Server error (attempt {attempt + 1}/{max_retries})")
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    raise e
            except requests.exceptions.RequestException as e:
                print(f"  ⚠️  Request error: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
        return None
    
    def resolve_location(self, location: str) -> Optional[Tuple[float, float]]:
        """
        Resolve location string to (lat, lon) coordinates.
        
        Args:
            location: Either "City, ST" format or "lat,lon" format
            
        Returns:
            (latitude, longitude) tuple or None
        """
        # Check if it's already lat,lon
        if ',' in location:
            parts = location.split(',')
            try:
                lat = float(parts[0].strip())
                lon = float(parts[1].strip())
                # Validate range
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    return (lat, lon)
            except ValueError:
                pass
        
        # Check known cities
        location_lower = location.lower().strip()
        if location_lower in self.CITY_COORDS:
            return self.CITY_COORDS[location_lower]
        
        print(f"  ⚠️  Unknown location: {location}. Add coordinates to CITY_COORDS or use lat,lon format.")
        return None
    
    def get_grid_point(self, lat: float, lon: float) -> Optional[Dict]:
        """
        Get NWS grid point metadata for coordinates.
        
        Returns dict with:
            - office: Weather forecast office
            - gridX, gridY: Grid coordinates
            - forecast_url: URL for detailed forecast
            - forecast_hourly_url: URL for hourly forecast
        """
        url = f"{self.BASE_URL}/points/{lat:.4f},{lon:.4f}"
        data = self._make_request(url)
        
        if not data or 'properties' not in data:
            return None
        
        props = data['properties']
        return {
            'office': props.get('gridId'),
            'gridX': props.get('gridX'),
            'gridY': props.get('gridY'),
            'forecast_url': props.get('forecast'),
            'forecast_hourly_url': props.get('forecastHourly'),
            'city': props.get('relativeLocation', {}).get('properties', {}).get('city', ''),
            'state': props.get('relativeLocation', {}).get('properties', {}).get('state', '')
        }
    
    def fetch_alerts(self, state: str = None, limit: int = 50) -> List[Dict]:
        """
        Fetch active weather alerts.
        
        Args:
            state: Two-letter state code (e.g., 'IL', 'TX') or None for all alerts
            limit: Maximum number of alerts to return
            
        Returns:
            List of normalized alert documents
        """
        url = f"{self.BASE_URL}/alerts/active"
        if state:
            url += f"?area={state.upper()}"
        
        data = self._make_request(url)
        if not data or 'features' not in data:
            return []
        
        documents = []
        for feature in data['features'][:limit]:
            props = feature.get('properties', {})
            
            # Build narrative text from available fields
            narrative_parts = []
            if props.get('description'):
                narrative_parts.append(props['description'])
            if props.get('instruction'):
                narrative_parts.append(f"Instructions: {props['instruction']}")
            
            narrative_text = " ".join(narrative_parts)
            if not narrative_text:
                continue  # Skip alerts without text
            
            # Generate stable ID
            alert_id = props.get('id') or self._generate_id(
                f"alert-{props.get('event')}-{props.get('onset')}"
            )
            
            # Extract location
            area_desc = props.get('areaDesc', 'Unknown')
            
            documents.append({
                'id': alert_id,
                'location': area_desc,
                'source_type': 'alert',
                'headline': props.get('headline'),
                'event': props.get('event'),
                'narrative_text': narrative_text,
                'issued_at': self._parse_timestamp(props.get('sent')),
                'effective_at': self._parse_timestamp(props.get('effective')),
                'payload': props  # Raw dict - Json() wrapper applied in app.py
            })
        
        return documents
    
    def fetch_forecast(self, lat: float, lon: float) -> List[Dict]:
        """
        Fetch detailed forecast narrative for location.
        
        Returns:
            List of normalized forecast documents (one per period)
        """
        grid = self.get_grid_point(lat, lon)
        if not grid or not grid.get('forecast_url'):
            return []
        
        data = self._make_request(grid['forecast_url'])
        if not data or 'properties' not in data or 'periods' not in data['properties']:
            return []
        
        location_str = f"{grid.get('city', 'Unknown')}, {grid.get('state', '')}".strip(', ')
        documents = []
        
        for period in data['properties']['periods']:
            narrative_text = period.get('detailedForecast', '')
            if not narrative_text:
                continue
            
            # Generate stable ID
            doc_id = self._generate_id(
                f"forecast-{lat}-{lon}-{period.get('number')}-{period.get('startTime')}"
            )
            
            documents.append({
                'id': doc_id,
                'location': location_str,
                'source_type': 'forecast',
                'headline': period.get('name'),
                'event': None,
                'narrative_text': narrative_text,
                'issued_at': self._parse_timestamp(data['properties'].get('updated')),
                'effective_at': self._parse_timestamp(period.get('startTime')),
                'payload': period  # Raw dict - Json() wrapper applied in app.py
            })
        
        return documents
    
    def fetch_hourly_forecast(self, lat: float, lon: float, hours: int = 24) -> List[Dict]:
        """
        Fetch hourly forecast narrative for location.
        
        Args:
            lat, lon: Coordinates
            hours: Number of hours to fetch (default 24)
            
        Returns:
            List of normalized hourly forecast documents
        """
        grid = self.get_grid_point(lat, lon)
        if not grid or not grid.get('forecast_hourly_url'):
            return []
        
        data = self._make_request(grid['forecast_hourly_url'])
        if not data or 'properties' not in data or 'periods' not in data['properties']:
            return []
        
        location_str = f"{grid.get('city', 'Unknown')}, {grid.get('state', '')}".strip(', ')
        documents = []
        
        for period in data['properties']['periods'][:hours]:
            # Hourly forecasts typically have shortForecast, not detailedForecast
            narrative_text = period.get('shortForecast', '') or period.get('detailedForecast', '')
            if not narrative_text:
                continue
            
            doc_id = self._generate_id(
                f"hourly-{lat}-{lon}-{period.get('number')}-{period.get('startTime')}"
            )
            
            documents.append({
                'id': doc_id,
                'location': location_str,
                'source_type': 'hourly',
                'headline': period.get('name'),
                'event': None,
                'narrative_text': narrative_text,
                'issued_at': self._parse_timestamp(data['properties'].get('updated')),
                'effective_at': self._parse_timestamp(period.get('startTime')),
                'payload': period  # Raw dict - Json() wrapper applied in app.py
            })
        
        return documents
    
    def harvest_location(self, location: str, include_hourly: bool = False) -> List[Dict]:
        """
        Harvest all available weather data for a location.
        
        Args:
            location: City, State or lat,lon
            include_hourly: Whether to fetch hourly forecasts (can be verbose)
            
        Returns:
            Combined list of alert and forecast documents
        """
        coords = self.resolve_location(location)
        if not coords:
            return []
        
        lat, lon = coords
        print(f"  Fetching data for {location} ({lat:.4f}, {lon:.4f})...")
        
        documents = []
        
        # Fetch forecasts
        forecast_docs = self.fetch_forecast(lat, lon)
        documents.extend(forecast_docs)
        print(f"    ✓ {len(forecast_docs)} forecast periods")
        
        # Optionally fetch hourly
        if include_hourly:
            hourly_docs = self.fetch_hourly_forecast(lat, lon)
            documents.extend(hourly_docs)
            print(f"    ✓ {len(hourly_docs)} hourly forecasts")
        
        return documents
    
    @staticmethod
    def _generate_id(content: str) -> str:
        """Generate stable SHA256 ID from content."""
        return hashlib.sha256(content.encode()).hexdigest()[:32]
    
    @staticmethod
    def _parse_timestamp(ts_str: Optional[str]) -> Optional[datetime]:
        """Parse ISO 8601 timestamp string to datetime."""
        if not ts_str:
            return None
        try:
            # Handle both formats: with and without microseconds
            for fmt in ['%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S.%f%z']:
                try:
                    return datetime.strptime(ts_str, fmt)
                except ValueError:
                    continue
            return None
        except Exception:
            return None


if __name__ == "__main__":
    # Test the client
    client = WeatherClient()
    
    print("Testing NWS API Client...\n")
    
    # Test alerts
    print("Fetching alerts for Illinois...")
    alerts = client.fetch_alerts(state='IL', limit=3)
    print(f"Found {len(alerts)} alerts\n")
    
    # Test location harvest
    print("Harvesting data for Chicago, IL...")
    docs = client.harvest_location("Chicago, IL")
    print(f"\nTotal documents: {len(docs)}")
    
    if docs:
        print(f"\nSample document:")
        print(f"  ID: {docs[0]['id']}")
        print(f"  Location: {docs[0]['location']}")
        print(f"  Type: {docs[0]['source_type']}")
        print(f"  Headline: {docs[0]['headline']}")
        print(f"  Narrative (first 200 chars): {docs[0]['narrative_text'][:200]}...")
