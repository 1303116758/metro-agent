import sqlite3
import pandas as pd
from pandas.io.sql import to_sql

conn=sqlite3.connect("data/metro.db")

pd.read_csv("data/stations.csv").to_sql(
    "stations",conn,if_exists="replace",index=False
)
pd.read_csv("data/communities.csv").to_sql(
    "communities",conn,if_exists="replace",index=False
)

conn.close()
print("建库完成：data/metro.db")