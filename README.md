# Factory-to-Customer Shipping Route Efficiency Analysis for Nassau Candy Distributor

**Collaborating Organizations:** Unified Mentor & Nassau Candy Distributor  
**Domain:** Logistics Analytics & Supply Chain Route Intelligence  

## Project Overview
This project introduces route-level shipping intelligence for Nassau Candy Distributor, a national distributor that ships products from five factories to customers across the United States and Canada. By turning raw order and shipment records into lead-time, variability and delay metrics for every Factory → Region and Factory → State route, the system shows which routes are consistently efficient, which are delayed, and where geographic bottlenecks sit. The insights let the company move from reactive logistics decisions to data-driven ones.

## Repository Structure
This project separates the data preparation logic from the live web application:

* **`prep.py`**: The core data processing script. It validates dates, removes duplicates and invalid (negative) lead times, standardises geographic fields, corrects the Ship Date offset found in the source file, maps each product to its factory, calculates shipping lead time, and builds the route table (shipments, orders, average lead time, variability, delay frequency, efficiency score).
* **`app.py`**: The interactive Streamlit dashboard. It loads and prepares the data through `prep.py` and provides real-time, filterable visual analytics.
* **`requirements.txt`**: A list of required Python libraries to ensure a stable execution environment.
* **`Nassau_Candy_Distributor.csv`**: The raw input dataset containing 10,194 order lines (January 2024 to December 2025) with order and ship dates, ship mode, customer geography, product, sales, units, cost and gross profit.
* **`.streamlit/config.toml`**: Dashboard theme settings (accent colour). The app works in both light and dark mode.
* **`figures/`**: The six charts used in the research paper.

## Setup and Execution Instructions

Please follow these steps in order to replicate the environment and run the dashboard locally.

### 1. Install Dependencies
Ensure you have Python installed, then install the required libraries:

pip install -r requirements.txt

### 2. Keep the Files Together
Place `app.py`, `prep.py`, `Nassau_Candy_Distributor.csv` and the `.streamlit` folder in the same directory. 

*Note: Unlike a multi-step pipeline, no separate processing command is needed. The dashboard cleans and prepares the data automatically when it starts. If the CSV is missing, the app lets you upload it.*

### 3. Launch the Streamlit Dashboard
Start the live interactive web application:

streamlit run app.py

This will automatically open the dashboard in your default web browser (typically at `http://localhost:8501`).

Troubleshooting on Windows:
If you encounter streamlit : The term 'streamlit' is not recognized..., run the app directly through Python:

python -m streamlit run app.py
(Or use py -m streamlit run app.py if using the Python Launcher).

The web dashboard will automatically open in your default browser at http://localhost:8501.

## Dashboard Features
The resulting Streamlit application fulfills all project requirements, including:
1. **Summary:** Plain-English findings that update with your filters (fastest and slowest route, Standard vs Expedited gap, regional spread, bottleneck states), plus a monthly trend and a factory comparison.
2. **Route Efficiency Overview:** Average lead time by route, the top 10 most efficient and bottom 10 least efficient routes, a speed-versus-consistency chart, and a route performance leaderboard with an efficiency score (Factory → Region or Factory → State).
3. **Geographic Shipping Map:** A US heatmap of shipping efficiency (by efficiency score, lead time, delay frequency or volume) with the five factories marked, plus bottleneck states that combine high volume with slow delivery.
4. **Ship Mode Comparison:** Lead-time comparison across Same Day, First Class, Second Class and Standard Class, a Standard vs Expedited summary, and a descriptive cost-time view.
5. **Route Drill-Down:** State-level performance by factory and ship mode, a monthly trend, and order-level shipment timelines.
6. **Data Notes:** The cleaning steps, definitions and the date-correction method used.

**User controls (sidebar):** order date range, region, state / province, ship mode, factory, delay-threshold slider, minimum shipments per route, a Calibrated / Raw lead-time switch, and a one-click reset.

## Key Definitions
* **Lead time:** Ship Date minus Order Date, in days.
* **Delay frequency:** Percentage of shipments with a lead time above the threshold (default 6 days).
* **Route efficiency score:** Normalised lead-time performance from 0 to 100, where 100 is the fastest route shown.
* **Expedited shipping:** Same Day, First Class and Second Class. **Standard shipping:** Standard Class.

## Important Data Note
In the source file, the raw Ship Date minus Order Date gives lead times of 904 to 1,642 days, which cannot be real. The dates were shifted by whole years. The pipeline removes this offset for each Order-ID-year group using the median lead time of Same Day shipments (true lead time is about zero), which gives realistic lead times of 0 to 11 days. Three rows that turn negative after the correction are removed as invalid. The dashboard can show the raw dates with the **Lead-time basis** switch. Please confirm the true ship dates with the data owner.

## Key Findings
* Average lead time is about 4.0 days, and 6.4% of shipments take more than 6 days.
* Ship mode drives delivery speed: Standard Class averages 5.0 days against 2.4 days for Expedited, and ship mode explains about 66% of the variation in lead time.
* Regions are almost identical (3.92 to 4.05 days), so geography matters far less than shipping method.
* Bottleneck states (for example New Jersey, Tennessee, Oregon and Indiana) are mostly states that ship more orders by Standard Class.
