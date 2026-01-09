# NASA Earthdata Search, Download, & Visualize

### Contents  
1. search_downloadNASAData.py
2. visualizeDataOnly.py
3. Example geoJSON files  
4. environment.yml

### Environment Setup
First, create a new conda environment with environment.yml:  

```bash
conda env create -n pace-arset -f environment.yml
```

To activate the environment:
```bash
conda activate pace-arset
```

### Creating GeoJSON Files to Select Polygon Areas of Interest
It is recommended to use QGIS to create custom geoJson files.

Follow the steps below:
1. Insert a map layer of your choice, such as Google Maps Satellite view. You will be drawing on top of this map to select the desired polygon area.
2. Create a new Shapefile layer. Set the name of the file, and ensure that the dropdown selection is set to "Polygon."
3. Once you have created the layer, select it and click on the Pen icon to draw a polygon shape on the map.
4. When you have closed the shape, right-click on the shapefile layer and export as a geoJson file.
5. Save the geoJson file to a directory of your choice and customize the name as needed.

## Quick Notes on NASA PACE Data

### What is the difference in the processing levels?

- Level 0 = unprocessed, reconstructed instrument data
- Level 1 = minimal processing instrument data
    - Level 1A = raw instrument data with spacecraft telemetry
    - Level 1B = calibrated and geolocated instrument data
    - Level 1C = calibrated, geolocated, and co-registered to common grid
- Level 2 = deried geophysical science data products
- Level 3 = temporally and spatially composited (binned or mapped) Level 2 data
- Level 4 = geophysical products derived from combined Level 3 inputs/models

It is recommended to use L2 or L3 data, as they have already been processed. The resolution of L2 data is full resolution (about 1.2km) while the L3 data is a bit lower (about 4km).

### What are the data product suites?

The data product suites are compilations of related data products available in a single file. Some examples:
- Apparent Optical Properties (AOP) - includes products like remote sensing reflectance
- Inherent Optical Properties (IOP) - includes products like spectral phytoplankton absorption coefficient
- Biogeochemistry (BGC) - includes products like chlorophyll-a concentration
- Photosynthetically Available Radiation (PAR) - includes products like daily par scalar measurements

### For more notes and updated information:
Please refer to the official NASA sources:
- https://pace.oceansciences.org/access_pace_data.htm
- https://pace.oceansciences.org/data_table.htm

Or feel free to check my compilation of notes if you would like to find something specific:
- https://resolute-orangutan-58b.notion.site/NASA-PACE-296802aa569580059b76e4495fb3e0f6

## search_downloadNASAData.py

### Default Basic Use-case Example

Example: Creating a custom search instance

```python
from search_downloadNASAData import newSearch

# initialize the newSearch
mySearch = newSearch(instrument="oci", keyword="pace", shortname="PACE_OCI_L2_BGC", granule_name="*", tspan=("2025-07-01", "2025-07-31"), polyJsonFile="geoJSON_demos/lake_simcoe.geojson", cloud_cover=(0, 80), search_count=10)

# run the specified search and download requested data
mySearch.downloadData()
```

newSearch takes the following parameters:
- `instrument` (STRING, not case-sensitive)
    - the name of the NASA instrument
    - ex: `"OCI"`, 
- `keyword` (STRING), OPTIONAL
    - any specifying keywords to narrow the search
    - ex: `"pace"`
- `shortname` (STRING)
    - the shortname of the desired dataset
    - ex: `"PACE_OCI_L2_BGC"`
- `granule_name` (STRING), OPTIONAL
    - additional filtering of specific granules to only include those with `granule_name` in the file name
    - ex: `"*.DAY.*"`
    - *Note: an asterisk* (\*) *denotes wildcard content. In the example* `*.DAY.*`*, a granule with the name* `"abcd.efg.DAY.rst.jklmn.7890.nc"` *would be included.*
- `tspan` (TUPLE (STRING `day_1`, STRING `day_2`)), OPTIONAL
    - restrict the data timespan to be between `day_1` and `day_2` (inclusive), where `day_1` and `day_2` are the start date and end date strings formatted as `"yyyy-mm-dd"`
    - ex: `("2025-07-01", "2025-09-30")`
        - filter granules from July 1, 2025 to Sep. 30, 2025
- `polyJsonFile` (STRING), OPTIONAL
    - the full path to the target geoJson file containing the shape information of an area to be included in the granules
    - ex: `"geoJSON_demos/lake_simcoe.geojson"`
- `cloud_cover` (TUPLE (INT `min_cloud`, INT `max_cloud`)), OPTIONAL
    - restrict the cloud coverage to be between `min_cloud` and `max_cloud` percent (inclusive)
    - ex: `(0, 75)`
        - filter granules with 0% to 75% cloud coverage
    - *Note: the* `cloud_cover` *filter is not available for Level 1 or Level 0 data.*
- `search_count` (INT), OPTIONAL
    - specify the number of granules to be downloaded
    - ex: `10`
        - will only download 10 files (if less than 10 files exist, then it will download the maximum number of files possible)
    - *Note: to download all data, set* `search_count = -1`*.*

### Interactive Search and Download
To run interactive search and download, enter in the terminal:  

```bash
python search_downloadNASAData.py
```

Then, enter search parameters as prompted and download the filtered data at the end.

#### Part 1: Dataset Search  

Dataset search parameter prompts:
- Instrument: the name of the NASA instrument
    - ex: `oci`
- Keyword (optional): any other keywords to filter the initial data search
    - ex: `pace`

A list of valid dataset shortnames will be returned. For example:
```bash
Current available datasets: ['PACE_OCI_L1B_SCI', 'PACE_OCI_L2_AOP', 'PACE_OCI_L2_AOP_NRT', 'PACE_OCI_L2_BGC_NRT', 'PACE_OCI_L3M_CHL_NRT', 'PACE_OCI_L2_AER_UAA', 'PACE_OCI_L2_BGC', 'PACE_OCI_L2_SFREFL', ... 'PACE_OCI_L2_LANDVI_NRT', 'PACE_OCI_L1A_SCI', 'PACE_OCI_L0_SCI']
```
The dataset search parameters may be recursively modified to check new datasets. Otherwise, continue to data granule search.

#### Part 2: Data Granule Search

Data granule search parameter prompts:
- Shortname: the full shortname of the dataset
    - ex: `PACE_OCI_L2_BGC`
    - the shortname should be chosen directly from the list provided by the dataset search
- Granule name (optional): extra string filtering using the granule name
    - ex: `*.DAY.*`
- Start time (optional): minimum start date that the data was acquired, formatted as yyyy-mm-dd
    - ex: `2025-07-01`
- End time (optional): maximum end date that the data was acquired, formatted as yyyy-mm-dd
    - ex: `2025-09-30`
- Polygon geoJSON file (optional): full path of the geoJson file containing shape coordinates to be included in the granule area
    - ex: `geoJSON_demos/lake_simcoe.geojson`
- Min cloud coverage (optional): minimum percentage cloud coverage allowed for the data granule
    - ex: `0`
- Max cloud coverage (optional): maximum percentage cloud coverage allowed for the data granule
    - ex: `80`

A list of up to 10 example data granules and details will be returned, as well as the number of granules found. For example:

```bash
Granules found: 74047
Data search result samples: [Collection: {'ShortName': 'PACE_OCI_L2_BGC', 'Version': '3.1'}
Spatial coverage: {'HorizontalSpatialDomain': {'Geometry': {'GPolygons': [{'Boundary': {'Points': [{'Latitude': 55.53328, 'Longitude': -158.936}, {'Latitude': 48.9575, 'Longitude': 162.20712}, {'Latitude': 32.2551, 'Longitude': 172.73434}, {'Latitude': 37.77998, 'Longitude': -158.38428}, {'Latitude': 55.53328, 'Longitude': -158.936}]}}]}}}
Temporal coverage: {'RangeDateTime': {'EndingDateTime': '2024-03-05T00:13:57Z', 'BeginningDateTime': '2024-03-05T00:08:58Z'}}
Size(MB): 14.4539213180542
...
]
```
The data granule search parameters may be modified to add extra filtering. Otherwise, continue to data download.

#### Part 3: Data Download
Data download parameter prompts:
- Number of granules to download (optional): the number of data granules that will be downloaded, where `-1` selects all available granules
    - ex: `10`

The number of granules to be downloaded can be modified recursively before the final download process. Data will be downloaded automatically to a default directory: `./default/` or `./[geoJsonfilename]` if a polygon geoJson file is specified.

The downloaded data granule names and directories will be displayed. For example:

```bash
Downloaded data granules: [WindowsPath('default/2025-12-01/13_04_46_PACE_OCI_L2_BGC/PACE_OCI.20240305T000858.L2.OC_BGC.V3_1.nc'), ...]     
Data downloaded successfully: [WindowsPath('default/2025-12-01/13_04_46_PACE_OCI_L2_BGC/PACE_OCI.20240305T000858.L2.OC_BGC.V3_1.nc'), ...] 
```

## visualizeDataOnly.py
### Default Basic Use-case Example

Example 1: Generating a basic map of downloaded chlorophyll-a data, overlaid by the polygon area of interest.

```python
from visualizeDataOnly import visData

filePath = r"\lake_simcoe\2025-11-27\09_07_57_PACE_OCI_L2_BGC"

polygon = [(-79.39624732060886, 44.587995618762584), (-79.40954754561004, 44.587995618762584), ... (-79.39624732060886, 44.587995618762584)]

myVis = visData(parentDir=filePath, filenames=["PACE_OCI.20240305T181043.L2.OC_BGC.V3_1.nc"] var_name="chlor_a", polygonCoords=polygon, count=10, saveVis=True, showVis = True)

myVis.runVis()
```

Example 2: Generating a 2-D spectral graph of downloaded spectral reflectance data at 300nm wavelength.

```python
from visualizeDataOnly import visData

filePath = r"\lake_simcoe\2025-11-18\11_55_19_PACE_OCI_L2_AOP"

polygon = [(-79.39624732060886, 44.587995618762584), (-79.40954754561004, 44.587995618762584), ... (-79.39624732060886, 44.587995618762584)]

myVis = visData(parentDir=filePath, var_name="Rrs", band_name="wavelength_3d", band_val=300, polygonCoords=polygon, count=10, saveVis=True, showSpec = True)

myVis.runVis()
```

visData takes the following parameters:
- `parentDir` (STRING), OPTIONAL
    - the parent directory of the data granules to be visualize
    - ex: `r"./searchData_Visualizations"`
- `filenames` (LIST [STRING, ... STRING]), OPTIONAL
    - the filenames of the data granules to be visualized
    - ex: `["PACE_OCI.20240305T181043.L2.OC_BGC.V3_1.nc"]`
- `count` (INT), OPTIONAL
    - if preferred, a sample of data of size `count` can be automatically selected from the parent directory instead of specifying `filenames`
    - ex: `10`
    - *Note: specifying* `filenames` *will override* `count`*.*
- `var_name` (STRING)
    - the name of the variable to be visualized, as formatted in the file parameters
    - ex: `"chlor_a"`
- `band_name` (STRING), OPTIONAL
    - the name of the spectral band to be visualized, if available, as formatted in the file parameters
    - ex: 'wavelength_3d'
- `band_val` (INT), OPTIONAL
    - the value of the spectral band to be visualized
    - ex: `100`
        - displays the spectral band at 100nm
- `polygonCoords` (LIST [TUPLE (FLOAT, FLOAT), ... TUPLE (FLOAT, FLOAT)]), OPTIONAL
    - list of polygon coordinates to specify a target area to be visualized
    - ex: `[(-79.39624732060886, 44.587995618762584), (-79.40954754561004, 44.587995618762584), ... (-79.39624732060886, 44.587995618762584)]`
- `randomized` (BOOLEAN), OPTIONAL
    - if true, indicate that the files should be shuffled and visualized in a random order; false to keep the default order
    - ex: `True`
- `scale_upper_lim` (INT), OPTIONAL
    - the upper limit to set for the plotting scale. Leaving this parameter blank allows matplotlib to decide on the scaling automatically
    - ex: `10`
- `saveVis` (BOOLEAN)
    - whether to save the visualized data (True to save the visualization, and False otherwise)
    - ex: `True`
- `showSpec` (BOOLEAN)
    - whether to show spectral 2D-graphical data (True) or the mapped data (False)
    - ex: `False`
- `meanData` (BOOLEAN), OPTIONAL
    - for Level 3 data, there is an option to display mean data by compiling all data in the current parent directory (data aggregation) to reduce the effect of cloud masking in short timespans. True to calculate and visualize mean data, and False otherwise
    - ex: `False`
- `visSaveDir` (STRING)
    - the full path to the save directory for visualizations
    - ex: `r"default/myVisualizations"`
- `showVis` (BOOLEAN)
    - display the visualization as a popup matplot (True to show the display or False to skip the display)
    - ex: `True`

### Interactive Visualization

To run interactive visualization, enter in the terminal:  

```bash
python visualizeDataOnly.py
```

Then, enter visualization parameters as prompted and save/display the data at the end.

#### Part 1: Initial File Search

File search parameter prompts:
- Parent directory: the path to the parent directory containing all files to be visualized
    - ex: `searchData_Visualizations\`

A list of all allowable files for visualization (.nc files) will be displayed. For example:

```bash
Current filenames in this directory: ['16_25_33_PACE_OCI_L2_BGC_NRT\\PACE_OCI.20250702T002640.L2.OC_BGC.V3_1.NRT.nc', ... '16_33_19_PACE_OCI_L2_BGC_NRT\\PACE_OCI.20250702T002640.L2.OC_BGC.V3_1.NRT.nc']
```

The parent directory may be modified if necessary. Otherwise, continue with file search.

File search additional parameter prompts:
- Filenames (optional): list of specific filenames to be visualized, selected from the current available filenames previously displayed
    - ex: `PACE_OCI.20250702T002640.L2.OC_BGC.V3_1.NRT.nc`
- Number of files (optional): the number of files to be visualized, which will be selected from the current available files
    - ex: `10`
- Randomized (optional): whether to randomize the order in which to visualize the files. If no randomization is applied, the files will be visualized in the default order (alphabetical and temporal)
    - ex: `Y`
        - the files will be randomized during the visualization

#### Part 2: Individual Data Processing

The data files will be accessed individually for visualization. Enter prompts to specify the variables and data to be visualized.

Individual data processing parameters:
- Variable name: the name of the variable to be visualized, selected from the list of available variable names
    - ex: `Rrs`
- Band name (optional): the name of the spectral band data to be visualized, selected from the list of available band names
    - ex: `wavelength_3d`
- Band value (optional): the value of the spectral band to be visualized, selected from the range of available band values
    - ex: `300`

#### Part 3: Running Visualization

Additional visualization parameters:
- Polygon coordinates file (optional): full path of the geoJson file containing shape coordinates to be included in the visualization
    - ex: `geoJSON_demos/lake_simcoe.geojson`
- Max scaling (optional): maximum value for the colour bar scaling, if applicable (mapped data only)
    - ex: `10`
- Spectral graph (optional): whether to display a 2D spectral plot of data or the mapped colour-gradient data
    - ex: `Y`
        - a spectral graph will be displayed instead of a map
- Save figure (optional): whether to save the visualized figure
    - ex: `Y`
        - the visualized figure will be saved
- Save directory (optional): full path to the directory to save all visualizations
    - ex: `default/myVisualizations`
- Show figure (optional): whether to show the visualized figure
    - ex: `Y`
        - the visualized figure will be displayed in a separate window