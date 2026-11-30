"""
affordability: housing affordability across Italian comuni.

Modules
-------
config      folders, download links and analysis constants
errors      DataLoadError, the project's own exception
io_common   download helper shared by the loaders
io_mef      MEF incomes per comune (IRPEF)
io_omi      OMI house prices and rents per zone
io_geo      ISTAT list of comuni and boundaries
io_ecb      ECB mortgage rates and inflation (HICP)
io_processed  read the final tables made by scripts/build_dataset.py
cleaning    OMI codes, prices per zone and comune, changes, incomes, merge
inequality  income types and brackets, Lorenz curve, Gini
metrics     years of pay, mortgage share, salary needed, down payment, distance
stats       elasticity, Spearman, Kruskal-Wallis, quintile medians (scipy)
plots       the project's charts (matplotlib)
"""
