# Taiwan CAPE Option Removal Summary

## Issue
The app was showing Taiwan "CAPE" as 23.18, while MacroMicro shows the actual Taiwan Shiller CAPE as 43.72.

## Root Cause Analysis

### What is Shiller CAPE?
The **Shiller CAPE (Cyclically Adjusted Price-to-Earnings)** is calculated as:
```
CAPE = Price / (10-year average of inflation-adjusted earnings)
```

### What the app was calculating
The app was calculating a "CAPE" as:
```
"CAPE" = 10-year rolling average of P/E ratios
```

**These are fundamentally different calculations!**

- **True Shiller CAPE**: Uses inflation-adjusted earnings averaged over 10 years
- **App's calculation**: Simply averages the P/E ratios over 10 years

This explains the large discrepancy:
- MacroMicro's true CAPE: **43.72**
- App's 10-year PE average: **~23.18**

## Solution

### Why we can't use the real CAPE
1. MacroMicro's API requires authentication (`error #1158 #1170`)
2. The historical CAPE data requires a paid subscription
3. We cannot programmatically download the true Shiller CAPE data

### Changes Made

#### 1. `app.py`
- Removed the CAPE option dropdown for Taiwan market
- Added info message explaining why only Trailing P/E is available
- Simplified code by removing CAPE-related branches
- Added notes about MacroMicro's CAPE (~43.72) requiring paid subscription

#### 2. `data_fetcher.py`
- Modified `fetch_tw_pe_data()` to always use Trailing P/E (12-month average)
- Added warning messages when `use_cape=True` is passed
- Falls back to Trailing P/E with clear logging

## Current Behavior

### Taiwan Market
- **Valuation Method**: Trailing P/E (12-month average)
- **Data Source**: Goodinfo CSV + Yahoo Finance for live data
- **Latest Value**: ~38.42 (as of test run)

### US Market
- **Valuation Method**: True Shiller CAPE (from Robert Shiller's data)
- **Data Source**: shillerdata.com
- **Latest Value**: Available from the original data source

## User-Facing Changes

1. Taiwan market no longer shows a "CAPE" option in the sidebar
2. An info message explains that Trailing P/E is used
3. Documentation notes that true CAPE (~43.72) requires paid subscription

## Files Modified
- `app.py` - UI changes and code simplification
- `data_fetcher.py` - Data fetching logic changes

## Verification
Run `python scratch/test_tw_pe_trailing_only.py` to verify the changes work correctly.
