"""
Database Configuration for MySQL Connection
============================================

Configure your local MySQL database connection details here.
"""

import mysql.connector
from mysql.connector import Error
from decimal import Decimal

# ============================================================================
# DATABASE CONNECTION CONFIGURATION
# ============================================================================

DB_CONFIG = {
    "host": "localhost",           # Your MySQL host (usually localhost for local DB)
    "user": "root",                # Your MySQL username (default: root)
    "password": "Hexaware@123",   # Your MySQL password (change this!)
    "database": "orderbook",       # Your database name
    "port": 3306,                  # MySQL default port (usually 3306)
}

# ============================================================================
# HOW TO SET UP YOUR LOCAL MYSQL DATABASE
# ============================================================================

"""
STEP 1: Install MySQL Server
- Download from: https://dev.mysql.com/downloads/mysql/
- Or use: brew install mysql (on Mac) or apt-get install mysql-server (on Linux)

STEP 2: Start MySQL Service
- Windows: net start MySQL80 (or your version)
- Mac: brew services start mysql
- Linux: sudo systemctl start mysql

STEP 3: Create Database and Tables
- Open MySQL Command Line:
  mysql -u root -p
  (Enter your password when prompted)

- Create database:
  CREATE DATABASE IF NOT EXISTS orderbook;
  USE orderbook;

- Create sample_orders table:
  CREATE TABLE sample_orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    timestamp VARCHAR(20),
    type VARCHAR(50),
    order_id INT,
    size INT,
    price DECIMAL(10, 2),
    direction VARCHAR(10),
    ask_price1 DECIMAL(10, 2),
    ask_size1 INT,
    bid_price1 DECIMAL(10, 2),
    bid_size1 INT,
    INDEX idx_order_id (order_id),
    INDEX idx_timestamp (timestamp)
  );

- Insert sample data (from sample_dataset.csv or CSV file):
  Use MySQL Workbench or command:
  LOAD DATA LOCAL INFILE '/path/to/sample_dataset.csv'
  INTO TABLE sample_orders
  FIELDS TERMINATED BY ','
  IGNORE 1 ROWS;

STEP 4: Update DB_CONFIG Below
- Change "user" to your MySQL username (usually 'root')
- Change "password" to your MySQL password
- Verify "database" is 'orderbook'
- Verify "host" is 'localhost'
- Verify "port" is 3306 (default)

STEP 5: Verify Connection
- Run: python
  >>> from db_config import get_db_connection
  >>> conn = get_db_connection()
  >>> print("Connection successful!")
"""


# ============================================================================
# CONNECTION FUNCTIONS
# ============================================================================

def get_db_connection():
    """
    Establish connection to MySQL database
    Returns: mysql.connector.connection object
    """
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            db_info = connection.get_server_info()
            print(f"✅ Connected to MySQL Server version {db_info}")
            return connection
    except Error as e:
        print(f"❌ Error while connecting to MySQL: {e}")
        return None


def close_db_connection(connection):
    """Close MySQL connection"""
    if connection and connection.is_connected():
        connection.close()
        print("✅ MySQL connection closed")


def convert_decimal_to_float(data):
    """
    Convert Decimal objects to float for JSON serialization
    
    Args:
        data: List of dictionaries or single dict
    
    Returns:
        Data with all Decimal values converted to float
    """
    if isinstance(data, list):
        return [convert_decimal_to_float(item) for item in data]
    elif isinstance(data, dict):
        return {key: float(value) if isinstance(value, Decimal) else value for key, value in data.items()}
    elif isinstance(data, Decimal):
        return float(data)
    else:
        return data


def load_orderbook_data(limit=1000):
    """
    Load orderbook data from MySQL database
    
    Args:
        limit: Number of rows to load (default 1000)
    
    Returns:
        List of dictionaries with orderbook data (with Decimals converted to float)
    """
    connection = get_db_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        query = f"SELECT * FROM orders LIMIT {limit}"
        cursor.execute(query)
        data = cursor.fetchall()
        cursor.close()
        # Convert Decimal to float for JSON serialization
        return convert_decimal_to_float(data)
    except Error as e:
        print(f"❌ Error loading data: {e}")
        return []
    finally:
        close_db_connection(connection)


def get_orderbook_window(start_index=0, window_size=25):
    """
    Load a specific window of orderbook data
    
    Args:
        start_index: Starting row number (0-based)
        window_size: Number of rows in window (default 25)
    
    Returns:
        List of dictionaries for one window (with Decimals converted to float)
    """
    connection = get_db_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        query = f"""
            SELECT * FROM orders 
            LIMIT {window_size} OFFSET {start_index}
        """
        cursor.execute(query)
        data = cursor.fetchall()
        cursor.close()
        # Convert Decimal to float for JSON serialization
        return convert_decimal_to_float(data)
    except Error as e:
        print(f"❌ Error loading window: {e}")
        return []
    finally:
        close_db_connection(connection)


def get_total_orderbook_rows():
    """Get total number of rows in database"""
    connection = get_db_connection()
    if not connection:
        return 0
    
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM orders")
        count = cursor.fetchone()[0]
        cursor.close()
        return count
    except Error as e:
        print(f"❌ Error counting rows: {e}")
        return 0
    finally:
        close_db_connection(connection)


# ============================================================================
# TEST CONNECTION
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("Testing MySQL Database Connection")
    print("="*60)
    
    print(f"\nDatabase Configuration:")
    print(f"  Host: {DB_CONFIG['host']}")
    print(f"  Port: {DB_CONFIG['port']}")
    print(f"  User: {DB_CONFIG['user']}")
    print(f"  Database: {DB_CONFIG['database']}")
    
    print("\nTesting connection...")
    conn = get_db_connection()
    
    if conn:
        total_rows = get_total_orderbook_rows()
        print(f"✅ Total rows in database: {total_rows}")
        
        print("\nLoading first window (25 rows)...")
        window = get_orderbook_window(start_index=0, window_size=25)
        if window:
            print(f"✅ Loaded {len(window)} rows")
            print(f"\nFirst row sample:")
            for key, value in list(window[0].items())[:5]:
                print(f"  {key}: {value}")
        else:
            print("❌ No data found")
    else:
        print("❌ Failed to connect to database")
        print("\nPlease check:")
        print("1. MySQL is running: mysql -u root -p")
        print("2. Database 'orderbook' exists: SHOW DATABASES;")
        print("3. Update DB_CONFIG with correct credentials")
        print("4. Run: CREATE TABLE sample_orders (...)")
