import xarray as xr
import os
import glob
import sys
import random
import numpy as np
import json
import earthaccess
from xarray.backends.api import open_datatree
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as mPolygon
import cartopy.crs as ccrs
import cartopy.io.img_tiles as cimgt
import time
from datetime import datetime as dt
import logging
from search_downloadNASAData import CCWPolyOrient

#set up logger
FORMAT = '%(asctime)s - %(levelname)s - %(message)s'
logging.basicConfig(level=logging.DEBUG, format=FORMAT, stream=sys.stdout, force=True) #force output to stdout (unbuffered output)
logger = logging.getLogger(__name__) #new logger instance

timeFormat = "%Y-%m-%d\\%H_%M_%S"
parentDirDefault = ""
visSaveDirDefault = ""

IMAGETRIES = 5 #max 5 attempts to regenerate save figure
CONNECTIONSLEEPTIME = 2 #try to wait 2 s to retry image generation

class visData:
    def __init__(
            self,
            parentDir: str = parentDirDefault,
            filenames: list() = [],
            var_name: str = "",
            band_name: str="",
            band_val: int=-1,
            polygonCoords: list() =[],
            randomized: bool = False,
            count: int = 0,
            scale_upper_lim: int = -1,
            saveVis: bool = False,
            showSpec: bool = False,
            meanData: bool = False,
            visSaveDir: str = visSaveDirDefault,
            showVis: bool = True
        ):
        #init variables
        self.parentDir = parentDir
        self.filenames = filenames #store filenames to visualize
        self.var_name = var_name
        self.band_name = band_name
        self.band_val = band_val
        self.polygon_coords = polygonCoords
        self.randomized = randomized
        self.count = len(filenames) if filenames else count #how many files to process (overriden by #files if that is specified)
        self.scale_upper_lim = scale_upper_lim
        self.saveVis = saveVis
        self.showSpec = showSpec #whether to show spectral plot or map
        self.visSaveDir = visSaveDir
        self.meanData = meanData
        self.showVis = showVis
        self.timestamp = dt.now().strftime(timeFormat)

        self.all_paths = []
        self.paths = []

        #for the visualization methods later
        self.dt = {}
        self.var_name_list = []
        self.band_name_list = []
        self.band_size_vals = {}
        self.current_file = ""
        self.processLevel = -1
        self.var_name_data = []
        self.extent = []

        self.dt_varData = []

        self.dt_navData = []
        self.mergedData = []

        #check validity of args:
        self.checkArgs()

        #clear all variables:
        self.resetVisVars()

        # #get list of files
        # self.getFiles()
        
        # #check that all files exist in the parent directory
        # if self.filenames:
        #     self.validateFiles()

        # #make save dir if it does not exist
        # if saveVis:
        #     os.makedirs(self.visSaveDir, exist_ok=True)
        #     logger.debug(f"Save directory: {self.visSaveDir}")

        logger.debug("Visualize data initialized.")

    def getFiles(self):
        logger.debug(f"Searching for all data files in {self.parentDir}")
        self.all_paths = []
        for root, dirs, files in os.walk(self.parentDir):
            for file in files:
                if not file in self.all_paths:
                    self.all_paths.append(os.path.join(root, file))
        if not self.all_paths:
            logger.error("No files found.")
            return
        #sort the paths in alphabetical order
        self.all_paths.sort()
        logger.debug(f"Found {len(self.all_paths)} files.\nFilepaths: {self.all_paths}")

    def validateFiles(self):
        for file in self.filenames:
            fileFound = False
            for path in self.all_paths:
                if file in path and not file in self.paths:
                    logger.debug(f"File found: {file}")
                    self.paths.append(path)
                    fileFound = True
                    break
            if not fileFound:
                logger.debug(f"File does not exist in directory: {file} will not be included in visualization.")
        
        #update count
        if len(self.paths) != self.count:
            self.count = len(self.paths)
            logger.debug(f"File count updated: {self.count}")

        logger.debug(f"Files found in directory: {self.paths}")

    def getLevel(self, userPath: str=""):
        if userPath != "": self.current_file = userPath

        #check that the path is valid first
        if self.current_file == "" or not self.current_file in self.paths:
            logger.debug("Path invalid.")
            return
        
        logger.debug(f"Retrieving level for {self.current_file}")
        #check the filename to get the level
        # if "L0" in path:
        #     # self.processLevel = 0
        #     return 0
        if "L1B" in self.current_file:
            self.processLevel = 1
            # return 1
        elif "L2" in self.current_file:
            self.processLevel = 2
            # return 2
        elif "L3" in self.current_file:
            self.processLevel = 3
            # return 3
        else:
            logger.debug("Level is not valid for visualization.")
            self.processLevel = 3
            # return -1

    def checkArgs(self):
        #check parentDir exists
        if not os.path.exists(self.parentDir):
            logger.error(f"The parent dir does not exist: {self.parentDir}")
            return
        
        #check files
        #get list of files in the parent directory
        if not self.all_paths: self.getFiles()

        #check that count and scale lim are valid integers
        if self.count < 1:
            logger.debug("Count is less than 1. Setting to 1.")
            self.count = 1
        elif self.count > len(self.all_paths):
            logger.debug(f"Count is larger than available files. Setting to {len(self.all_paths)}")
            self.count = len(self.all_paths)

        # if self.scale_upper_lim < 1:
        #     logger.debug("Upper limit scale must be >=1. Setting to default 10.")
        #     self.scale_upper_lim = 10

        #check that polygon coords are valid if they exist
        if self.polygon_coords:
            logger.debug("Checking polygon coordinates.")
            self.polygon_coords = CCWPolyOrient(self.polygon_coords)
            logger.debug(f"Polygon coords: {self.polygon_coords}")

        
        #check that all files exist in the parent directory
        if self.filenames:
            self.validateFiles()
        else:
            #if no filenames entered, select first count files from all_path
            logger.debug(f"No filenames entered. Selecting {self.count} files.")
            if self.all_paths:
                if self.randomized:
                    shuffed_all_paths = random.sample(self.all_paths, len(self.all_paths))
                    for i in range(self.count): 
                        if not shuffed_all_paths[i] in self.paths:
                            self.paths.append(shuffed_all_paths[i])
                else:
                    for i in range(self.count):
                        if not self.all_paths[i] in self.paths: 
                            self.paths.append(self.all_paths[i])
                logger.debug(f"Current files: {self.paths}")
            else: logger.debug("No files in the path.")

        #make save dir if it does not exist
        if self.saveVis:
            os.makedirs(self.visSaveDir, exist_ok=True)
            logger.debug(f"Save directory: {self.visSaveDir}")

    #to update any arguments
    def updateArgs(
            self,
            parentDir: str = parentDirDefault,
            filenames: list() = [],
            var_name: str = "",
            band_name: str="",
            band_val: int=-1,
            polygonCoords: list()=[],
            randomized: bool = False,
            count: int = 0,
            scale_upper_lim: int = -1,
            saveVis: bool = False,
            showSpec: bool = False,
            meanData: bool = False,
            visSaveDir: str = visSaveDirDefault,
            showVis: bool = True,
        ):
        logger.debug("Checking updated arguments...")
        #check which args need to be updated
        if parentDir != parentDirDefault and parentDir != "" and parentDir != self.parentDir:
            self.parentDir = parentDir
            self.all_paths = [] #clear paths
            self.paths = []
            logger.debug(f"Changed parentDir to {parentDir}")

        if filenames and filenames != self.filenames:
            self.filenames = filenames
            logger.debug(f"Changed filenames to {filenames}")

        if var_name != "" and var_name != self.var_name:
            self.var_name = var_name
            logger.debug(f"Changed variable name to {var_name}")

        if band_name != "" and band_name != self.band_name:
            self.band_name = band_name
            logger.debug(f"Changed band name to {band_name}")

        if band_val >0 and band_val != self.band_val:
            self.band_val = band_val
            logger.debug(f"Changed band value to {band_val}")

        if polygonCoords and polygonCoords != self.polygon_coords:
            self.polygon_coords = polygonCoords
            self.extent = []
            logger.debug(f"Changed polygon coords to {polygonCoords}")

        if randomized != self.randomized:
            self.randomized = randomized
            logger.debug(f"Changed randomized to {randomized}")

        if count > 0 and count != self.count:
            self.count = count
            logger.debug(f"Changed filecount to {count}")
        
        if scale_upper_lim >0 and scale_upper_lim != self.scale_upper_lim:
            self.scale_upper_lim = scale_upper_lim
            logger.debug(f"Changed scale limit to {scale_upper_lim}")
     
        if saveVis != self.saveVis:
            self.saveVis = saveVis
            logger.debug(f"Changed saveVis to {saveVis}")

        if showSpec != self.showSpec:
            self.showSpec = showSpec
            logger.debug(f"Changed showSpec to {showSpec}")

        if meanData != self.meanData:
            self.meanData = meanData
            logger.debug(f"Changed meanData to {meanData}")

        if visSaveDir != visSaveDirDefault and visSaveDir != "" and visSaveDir != self.visSaveDir:
            self.visSaveDir = visSaveDir
            logger.debug(f"Changed visSaveDir to {visSaveDir}")

        if showVis != self.showVis:
            self.showVis = showVis
            logger.debug(f"Changed showVis to {showVis}")
        
        #validate args after updating
        self.checkArgs()

        #empty all visVars
        # self.resetVisVars()

    def resetVisVars(self):
        #set everything back to default for the next visualization
        self.dt = {}
        self.var_name_list = []
        self.band_name_list = []
        self.band_size_vals = {}
        # self.current_file = ""
        # self.processLevel = -1
        self.var_name_data = []
        self.timestamp = dt.now().strftime(timeFormat)

        #lvl 1:
        self.dt_varData = []

        #lvl2 & 3:
        self.dt_navData = []
        self.mergedData = []
        self.extent = []

        logger.debug("All visualization variables reset.")

    def runVis(self):
        self.resetVisVars()
        #iterate through the files in paths
        if not self.paths:
            logger.error("No files found.")
            return
        for path in self.paths:
            self.current_file = path
            logger.debug(f"Processing the current file: {self.current_file}")
            self.getLevel()
            #run the corresponding level processing for the file
            if self.processLevel == 1:
                self.L1BVis()
            elif self.processLevel == 2:
                self.L2Vis()
            elif self.processLevel == 3:
                self.L3Vis()
                if self.meanData:
                    logger.debug("Extracted mean data of all files in path.")
                    break
            else:
                logger.error("The file cannot be processed. Level not valid.")
            #reset all vis variables
            self.resetVisVars()

    #processing l1b data
    #fetch datatrees
    def getL1B_data(self, userPath: str=""):
        if userPath !="": self.current_file = userPath
        
        if not self.current_file or not os.path.exists(self.current_file):
            logger.debug(f"Invalid file: {self.current_file}")
            return
        
        self.dt = xr.open_datatree(self.current_file)
        logger.debug(f"Keys found: {list(self.dt.keys())}")
        #check if the observation_data group exists:
        if not "observation_data" in list(self.dt.keys()):
            logger.debug("The data granule does not contain observation_data. Invalid visualization.")
            return

        self.dt_varData = self.dt.get("observation_data") #obs_data contains dimensions, coordinates, and core science vars
        logger.debug("Opened observation_data group.")

        #update varname list
        if not self.dt_varData:
            logger.debug("Observation data is empty.")
            return
        self.var_name_list = list(self.dt_varData.keys())
        logger.debug(f"List of valid variable names: {self.var_name_list}")

    #to get bands data
    def getL1B_bandData(self):
        if not self.var_name_list or not self.var_name in self.var_name_list:
            logger.error("Variable not found.")
            return

        self.var_name_data = self.dt_varData[self.var_name]

        if not self.var_name_data.any():
            logger.error("Variable data does not exist.")
            return

        self.band_name_list = list(self.var_name_data.sizes)
        logger.debug(f"Band names: {self.band_name_list}")

        if not self.band_name_list:
            logger.error("No bands found for the given parameters.")
            return

        for i in self.band_name_list:
            self.band_size_vals[i] = self.var_name_data.sizes.get(i)

        logger.debug(f"Band values: {self.band_size_vals}")

        if not self.band_size_vals:
            logger.error("No values found for the bands.")
            return

    # #to separately fetch datavars from the whole tree
    # def getL1BVariables(self):
    #     if not self.dt:
    #         logger.debug(f"Invalid datatree.")
    #         return

    #     #open the whole datatree
    #     l1b_dt = xr.open_datatree(self.current_file)
    #     self.var_name_list = list(l1b_dt.keys())

    #visualization process data for l1b data
    def L1BVis(self):
        #get all relevant l1b data from the file
        self.getL1B_data()

        #ensure that var_name is valid
        if not self.var_name in self.var_name_list or self.var_name=="":
            logger.error(f"The variable name {self.var_name} is invalid.")
            return
        logger.debug("The variable name was found.")
        
        #check the band name and value
        self.getL1B_bandData()

        if self.band_name =="" or not self.band_name in self.band_name_list:
            logger.error("Band name not found.")
            return
        
        if not self.band_name == "" and not self.band_val in range(self.band_size_vals.get(self.band_name)) and not self.band_val<0:
            logger.error("Band value not found.")
            return
        
        for attempts in range(IMAGETRIES):
            try:
                #after all validated, we extract only the band value data (spectral line plot) and display/save
                plt.figure()
                if not self.showSpec:
                    logger.error("L1B must be spectral display. Defaulting...")
                    self.showSpec = True

                self.var_name_data.sel({self.band_name : self.band_val}).plot()

                #display or save as requested
                #if saveVis is true, save the plot and do not open it
                if self.saveVis:
                    visSaveDirPath = self.visSaveDir + f"\\{self.timestamp.split('\\')[0]}\\{self.current_file.__str__().split('\\')[-1].replace(".", "")}"
                    os.makedirs(visSaveDirPath, exist_ok=True) #create save dir if not exist
                    dataFileName = f"{self.timestamp.split("\\")[-1]}_{self.var_name}_{self.band_name}_{self.band_val}" if self.band_name != "" and self.band_val > 0 else f"{self.timestamp.split("\\")[-1]}_{self.var_name}"

                    plt.savefig(f"{visSaveDirPath}\\{dataFileName}.png")
                    logger.debug(f"Figure saved to: {visSaveDirPath}\\{dataFileName}.png")

                if self.showVis: plt.show() #display figure
                break
            except Exception as e:
                logger.error(f"Exception during L1vis: {e}")
                if(attempts < IMAGETRIES):
                    logger.error(f"Attempting to re-generate image. Retrying in {CONNECTIONSLEEPTIME}...")
                    time.sleep(CONNECTIONSLEEPTIME)

    #processing l2 data
    #fetch datatrees
    def getL2_data(self, userPath: str=""):
        if userPath !="": self.current_file = userPath
        if not self.current_file or not os.path.exists(self.current_file):
            logger.debug(f"Invalid file: {self.current_file}")
            return
        
        self.dt = xr.open_datatree(self.current_file)
        #check if the geophysical_data group exists:
        if not "geophysical_data" in list(self.dt.keys()):
            logger.error("The data granule does not contain geophysical_data. Invalid visualization.")
            return

        self.dt_varData = self.dt.get("geophysical_data").to_dataset() #geophys_data contains the actual geographical variable data
        logger.debug("Opened geophysical_data group.")

        #update varname list
        if not self.dt_varData:
            logger.error("Geophysical data is empty.")
            return
        self.var_name_list = list(self.dt_varData.keys())
        logger.debug(f"List of valid variable names: {self.var_name_list}")

        #also get the navigation data for plotting map later (coordinates)
        if not "navigation_data" in list(self.dt.keys()):
            logger.error("The data granule does not contain navigation_data. Invalid visualization.")
            return
        
        self.dt_navData = self.dt.get("navigation_data").to_dataset()

        if not self.dt_navData:
            logger.error("Navigation data is empty.")
            return

        #set the coordinates to pair nav data with geo data
        if "longitude" in list(self.dt_navData.keys()) or "latitude" in list(self.dt_navData.keys()):
            self.dt_navData = self.dt_navData.set_coords(("longitude", "latitude"))
            logger.debug("Set coordinates to long/lat.")
        else:
            logger.error(f"No valid coordinates.")
            return
        
        #if there is pixel control points variable, rename it to pixels per line (for plotting spectral data line graphs)
        if "pixel_control_points" in list(self.dt_navData.keys()):
            self.dt_navData = self.dt_navData.rename({"pixel_control_points": "pixels_per_line"})
            logger.debug("Renamed pixel_control_points to pixels_per_line.")

        #otherwise, continue
        logger.debug("No pixel_control_points found.")

    #to get bands/variable merged data
    def getL2_bandData(self):
        if not self.var_name_list or not self.var_name in self.var_name_list:
            logger.error("Variable not found.")
            return

        self.var_name_data = self.dt_varData[self.var_name]

        if not self.var_name_data.any():
            logger.error("Variable data does not exist.")
            return

        #merge the nav data with the variable data
        if not self.dt_navData:
            logger.error("Navigation data does not exist.")
            return
        
        self.mergedData = xr.merge((self.var_name_data, self.dt_navData.coords))
        logger.debug("Variable data merged with navigation data.")

        #extract new var_name_data from mergeddata:
        self.var_name_data = self.mergedData[self.var_name]
        logger.debug("Obtained merged variable data.")

        #plotting (either contains wavelength or no specified wavelength)
        self.band_name_list = list(self.var_name_data.sizes)

        if not self.band_name_list:
            logger.error("No bands found for the given parameters. Set showSpec to false.")
            self.showSpec = False
            return
        logger.debug(f"Available band names: {self.band_name_list}")

        for i in self.band_name_list:
            self.band_size_vals[i] = self.var_name_data.sizes.get(i)

        if not self.band_size_vals:
            logger.error("No values found for the bands.Set showSpec to false.")
            self.showSpec = False
            return

    def getPolygonCoordsExtent(self):
        if not self.polygon_coords: #no polygon file was passed, so show the whole map
            logger.debug("No coordpoints passed. Set to global default.")
            return
        
        maxX, maxY = float('-inf'), float('-inf')
        minX, minY = float('inf'), float('inf')

        logger.debug(f"All_coordpoints: {self.polygon_coords}")

        for pt in self.polygon_coords:
            if(pt[0]<minX): minX = pt[0] - 0.01
            if(pt[1]<minY): minY = pt[1] - 0.01
            if(pt[0]>maxX): maxX = pt[0] + 0.01
            if(pt[1]>maxY): maxY = pt[1] + 0.01
        
        #extent is a list of [xmin, xmax, ymin, ymax]
        # self.extent = [math.floor(minX), math.ceil(maxX), math.floor(minY), math.ceil(maxY)]

        if self.showSpec:
            logger.debug("Calculating a smaller bounding area for spectral analysis.")
            #calculate the middle
            disX = abs(maxX-minX)
            disY = abs(maxY-minY)
            midX = minX + disX/2
            midY = minY + disY/2
            #get a small square inside this range
            while disX > 0.5 or disY > 0.5:
                if disX > 0.5: disX/=2
                if disY > 0.5: disY/=2
            
            #set the new small bounding values
            minX = midX - disX
            maxX = midX + disX
            minY = midY - disY
            maxY = midY + disY

        self.extent = [minX, maxX, minY, maxY]
        logger.debug(f"Calculated extent limits: {self.extent}")

    def L2Vis(self):
        #get all relevant l2 data from the file
        self.getL2_data()

        #ensure that var_name is valid
        if not self.var_name in self.var_name_list or self.var_name=="":
            logger.error(f"The variable name {self.var_name} is invalid.")
            return
        logger.debug("The variable name was found.")
        
        if not self.dt_navData:
            logger.error("Navigation data is empty.")
            return

        #check the band name and value if they exist
        self.getL2_bandData()

        if not self.band_name in self.band_name_list and not self.band_name=="":
            logger.error("Band name not found.")
            return
        logger.debug(f"Band name found. Sizes: {self.band_size_vals.get(self.band_name)}")
        
        if not self.band_name=="" and not self.band_val in range(self.band_size_vals.get(self.band_name)) and not self.band_val<0:
            logger.error("Band value not found.")
            return
        
        logger.debug("Band name and value validated (or passed).")
        
        #after all validated, we extract only the band value data (spectral line plot) and display/save
        plt.figure()

        #get polygon bounding box if given
        self.extent = []
        self.getPolygonCoordsExtent()

        #plot dataset
        #if specific band name was not provided
        if not self.showSpec: ##mapping display
            ax = plt.axes(projection=ccrs.PlateCarree())
            #set extent for axes
            if self.extent:
                ax.set_extent(self.extent, crs=ccrs.PlateCarree())

            #add satellite google map background
            ax.add_image(cimgt.GoogleTiles(style="satellite"), 8)

            #add coastlines and gridlines
            ax.gridlines(draw_labels={"left":"y", "bottom": "x"})
            ax.coastlines(color="white", linewidth=.5, alpha=.9)

            if self.band_name=="":
                logger.debug("Plotting overall data.")
                self.var_name_data.plot(x="longitude", y="latitude", cmap="viridis", vmax=self.scale_upper_lim, ax=ax) if self.scale_upper_lim > 0 else self.var_name_data.plot(x="longitude", y="latitude", cmap="viridis", ax=ax)
            else:
                logger.debug(f"Plotting {self.band_name}: {self.band_val} data.")
                self.var_name_data.sel({self.band_name : self.band_val}).plot(x="longitude", y="latitude", cmap="viridis", vmax=self.scale_upper_lim, ax=ax) if self.scale_upper_lim > 0 else self.var_name_data.sel({self.band_name : self.band_val}).plot(x="longitude", y="latitude", cmap="viridis", ax=ax)

            if self.extent: #plot the target polygon on top if valid
                logger.debug("Plotting polygon.")
                polygon_outline = mPolygon(self.polygon_coords[:-1], closed=True, facecolor="none", edgecolor="red", linewidth=2)
                ax.add_patch(polygon_outline) #add polygon to map
        else: #want to plot the spectra
            if not self.extent: #need to have bounding box
                logger.error("The spectral plot cannot be generated without bounds.")
                return
            #extract bounded data
            boundedData = self.var_name_data.where(
                (
                    (self.mergedData["latitude"] > self.extent[-2])
                    & (self.mergedData["latitude"] < self.extent[-1])
                    & (self.mergedData["longitude"]> self.extent[0])
                    & (self.mergedData["longitude"] > self.extent[1])
                ),
                # drop = True,
            )
            logger.debug(f"Extracted bounded data: {boundedData.sizes}")
            stackedData = boundedData.stack({"pixel":["number_of_lines", "pixels_per_line"]}, create_index=False) #stack the spatial dimensiosn to make a new "pixel" dimension

            logger.debug("Plotting stacked data...")

            stackedData.plot.line(hue="pixel") #line plot of full spectrum for a given bounding area (in a new pixel dimension)
            #wavelengths are relative values (not correct values; to be corrected!!)

        #display or save as requested
        #if saveVis is true, save the plot and do not open it
        for attempts in range(IMAGETRIES):
            try:
                if self.saveVis:
                    visSaveDirPath = self.visSaveDir + f"\\{self.timestamp.split('\\')[0]}\\{self.current_file.__str__().split('\\')[-1].replace(".", "")}"
                    os.makedirs(visSaveDirPath, exist_ok=True) #create save dir if not exist
                    dataFileName = f"{self.timestamp.split("\\")[-1]}_{self.var_name}_{self.band_name}_{self.band_val}" if self.band_name != "" and self.band_val > 0 else f"{self.timestamp.split("\\")[-1]}_{self.var_name}"

                    plt.savefig(f"{visSaveDirPath}\\{dataFileName}.png")
                    logger.debug(f"Figure saved to: {visSaveDirPath}\\{dataFileName}.png")

                if self.showVis: plt.show() #display figure
                break
            except Exception as e:
                logger.error(f"Exception during L2vis: {e}")
                if attempts < IMAGETRIES:
                    logger.error(f"Attempting to re-generate image. Retrying in {CONNECTIONSLEEPTIME}...")
                    time.sleep(CONNECTIONSLEEPTIME)

    #processing l3 data
    #fetch datatrees
    def getL3_data(self, userPath: str=""):
        if userPath !="": self.current_file = userPath
        if not self.current_file or not os.path.exists(self.current_file):
            logger.debug(f"Invalid file: {self.current_file}")
            return
        
        if self.meanData:
             #combine all granules inside of paths
            self.dt = xr.open_mfdataset(self.paths, combine="nested", concat_dim="date") #paths should be temporally sorted
        else:
            self.dt = xr.open_datatree(self.current_file)

        #update varname list
        if not self.dt:
            logger.error("Data is empty.")
            return
        self.var_name_list = list(self.dt.keys())
        logger.debug(f"List of valid variable names: {self.var_name_list}")

    def getL3_varData(self):
        if not self.var_name_list or not self.var_name in self.var_name_list:
            logger.error("Variable not found.")
            return

        if self.meanData:
            self.var_name_data = np.log10(self.dt[self.var_name])
            if not "date" in list(self.var_name_data.sizes):
                logger.error("The mean cannot be calculated without date.")
                return
            
            long_name = self.var_name_data.attrs["long_name"]
            units = f'lg({self.var_name_data.attrs["units"]})'
            
            logger.debug("Calculating the mean data")
            self.var_name_data = self.var_name_data.mean("date")

            logger.debug(f"The variable data avg: {self.var_name_data}")

            # self.var_name_data = self.var_name_data.attrs.update(
            #     {
            #         "long_name": long_name,
            #         "units": units,
            #     }
            # )
            logger.debug(f"Mean variable name data: {self.var_name_data}")
        else:
            self.var_name_data = self.dt[self.var_name]
            logger.debug(f"Variable name data: {self.var_name_data}")

    def L3Vis(self):
        self.getL3_data()

        if not self.var_name in self.var_name_list:
            logger.error("Variable not found.")
            return
        
        self.getL3_varData()

        if not self.var_name_data.any():
            logger.error("No variable data.")
            return

        #start the plot
        plt.figure()
        ax = plt.axes(projection=ccrs.PlateCarree())

        #plot extent if polygon was given
        self.extent = []
        self.getPolygonCoordsExtent()

        if not self.meanData:
            if self.polygon_coords:
                self.var_name_data = self.var_name_data.sel({"lat": slice(self.extent[-2], self.extent[-1]), "lon": slice(self.extent[0], self.extent[1])})
            self.var_name_data.plot(cmap="viridis", vmin=0, vmax=self.scale_upper_lim, ax=ax) if self.scale_upper_lim > 0 else self.var_name_data.plot(cmap="viridis", vmin=0, ax=ax)
        else:
            if self.extent:
                ax.set_extent(self.extent, crs=ccrs.PlateCarree())
                logger.debug(f"Set extent to {self.extent}")
                self.var_name_data.plot(cmap="viridis", vmin=0, vmax=self.scale_upper_lim, ax=ax) if self.scale_upper_lim > 0 else self.var_name_data.plot(cmap="viridis", ax=ax)
            else: self.var_name_data.plot(aspect=2, size=4, cmap="viridis", vmin=0, vmax=self.scale_upper_lim) if self.scale_upper_lim > 0 else self.var_name_data.plot(aspect=2, size=4, cmap="viridis")

            #plot the polygon from the json coords (if it exists)
            if self.polygon_coords:
                polygon_outline = mPolygon(self.polygon_coords[:-1], closed=True, facecolor="none", edgecolor="red", linewidth=2)
                ax.add_patch(polygon_outline) #add polygon to map

        #add satellite google map background
        ax.add_image(cimgt.GoogleTiles(style="satellite"), 8)

        ax.coastlines(color="white", linewidth=.5, alpha=.9)
        ax.gridlines(draw_labels = {"left":"y", "bottom":"x"})
        
        #display or save as requested
        #if saveVis is true, save the plot and do not open it
        for attempts in range(IMAGETRIES):
            try:
                if self.saveVis:
                    visSaveDirPath = self.visSaveDir + f"\\{self.timestamp.split('\\')[0]}\\{self.current_file.__str__().split('\\')[-1].replace(".", "")}"
                    os.makedirs(visSaveDirPath, exist_ok=True) #create save dir if not exist
                    dataFileName = f"{self.timestamp.split("\\")[-1]}_{self.var_name}_{self.band_name}_{self.band_val}" if self.band_name != "" and self.band_val > 0 else f"{self.timestamp.split("\\")[-1]}_{self.var_name}"

                    plt.savefig(f"{visSaveDirPath}\\{dataFileName}.png")
                    logger.debug(f"Figure saved to: {visSaveDirPath}\\{dataFileName}.png")

                if self.showVis: plt.show() #display figure
            except Exception as e:
                    logger.error(f"Exception during L2vis: {e}")
                    if attempts < IMAGETRIES:
                        logger.error(f"Attempting to re-generate image. Retrying in {CONNECTIONSLEEPTIME}...")
                        time.sleep(CONNECTIONSLEEPTIME)

def processPolygonFile(polyJsonFile):
    logger.debug("Fetching polygon coordinates.")

    #read shape file
    try:
        shapef_name = open(polyJsonFile)
        shapef = json.load(shapef_name)
        shapef = shapef["features"]
        shapef_geo = shapef[0]["geometry"] #extract geometry entry

        all_coordPoints = [] #make sure the all_coordPoints array is empty

        #IMPORTANT: Notes on the required format for coordinate points file
            #coordpoints must be list in CCW order
            #first coordpoint must be the same as the last point (to form a closed polygon)

        #read tuple coordinate points into the array
        for i in shapef_geo["coordinates"][0][0]:
            x, y = float(i[0]), float(i[1])
            all_coordPoints.append((x, y)) #assumes the file is CCW by default, and appends points to the end of the list
        
        #ensure the points are in CCW order
        all_coordPoints = CCWPolyOrient(all_coordPoints)
        return all_coordPoints
    except Exception as e:
        logger.error(f"Exception in getCoordPoints with message: {e}")
        return []

if __name__ == "__main__":
    newUserVis = "R"
    while newUserVis == "R":
        print("Starting Data Visualization\n\n")

        startVis = "R"
        while startVis == "R":
            userVis = visData()

            print("New Visualization Started.\n")

            modifyArg = "R"

            print("Please enter visualization parameters below:\n")

            while modifyArg == "R":
                userParentDir = input("Parent directory (full path): ")

                while not os.path.exists(userParentDir):
                    if userParentDir == "": break
                    print("Directory does not exist. Please try again.\n")
                    userParentDir = input("Parent directory (full path): ")
                                
                #fetch all filenames
                userVis.updateArgs(parentDir=userParentDir)

                if not userVis.paths:
                    print("The path is empty. Choose another directory.")
                    continue

                print(f"Current filenames in this directory: {userVis.all_paths}")

                modifyArg = input("Enter R to modify parent directory. Enter any other key to continue: ").capitalize()

            modifyArg = "R"
            userFilenames = []
            
            while modifyArg == "R":
                userFilename=input("Enter filenames to visualize: ")
                if userFilename != "" and not userFilename in userFilenames: userFilenames.append(userFilename)

                print(f"Current specified filenames to visualize: {userFilenames}")

                modifyArg = input("Enter R to add more filenames. Enter any other key to continue: ").capitalize()
            
            userVis.updateArgs(filenames=userFilenames)

            modifyArg = "R"
            
            while modifyArg == "R":
                userCount=input("Enter number of files to visualize: ")
                if userCount != "": userCount = int(userCount)
                else: userCount = 0

                userRandomized = input("Enter Y to randomize the files, or any other key to proceed in temporal order: ")
                userRandomized = True if userRandomized == "Y" else False

                modifyArg = input("Enter R to change the filecount or randomization. Enter any other key to continue: ").capitalize()
            
            userVis.updateArgs(count=userCount, randomized=userRandomized)

            #display current paths files
            print(f"Current files to be processed: {userVis.paths}")

            #get example file variables
            #assume all files in the directory are the same dataset
            userVis.getLevel(userVis.paths[0])
            userLevel = userVis.processLevel

            #print variable names
            logger.debug("Accessing variable names.")
            if userLevel == 1:
                userVis.getL1B_data(userVis.paths[0])
            elif userLevel == 2:
                userVis.getL2_data(userVis.paths[0])
            elif userLevel == 3:
                userVis.getL3_data(userVis.paths[0])
            else:
                print("Error in retrieving level of files. Restarting.")
                continue

            if not userVis.var_name_list:
                print("No variable names found. Restarting.")
                continue

            print(f"Variable names available: {userVis.var_name_list}")

            modifyArg = "R"
            while modifyArg == "R":
                userVarName = input("Enter a variable name: ")

                if not userVarName in userVis.var_name_list:
                    print("The variable name is not valid.")
                    continue

                userVis.updateArgs(var_name=userVarName)

                modifyArg = input("Enter R to modify the variable name, or any other key to continue: ").capitalize()

            #print band names
            logger.debug("Retrieving band data.")
            if userLevel == 1:
                userVis.getL1B_bandData()
            elif userLevel == 2:
                userVis.getL2_bandData()
            elif userLevel == 3:
                userVis.getL3_varData()
            else:
                print("Error in retrieving level of files. Restarting.")
                continue

            if not userVis.band_name_list and not userLevel == 3:
                print("No band names found. Restarting.")
                continue

            print(f"Band names available: {userVis.band_name_list}")

            modifyArg = "R"
            while modifyArg == "R" and userLevel != 3:
                userBandName = input("Enter the band name: ")
                if not userBandName in userVis.band_name_list and not userBandName =="":
                    print("The band name is invalid. Please try again.\n")
                    continue

                userVis.updateArgs(band_name=userBandName)
                modifyArg = input("Enter R to modify the band name, or any other key to continue: ").capitalize()
        
            #check the band vals
            #print band balues
            if userLevel == 1:
                userVis.getL1B_bandData()
            elif userLevel == 2:
                userVis.getL2_bandData()
            elif userLevel == 3:
                userVis.getL3_varData()
            else:
                print("Error in retrieving level of files. Restarting.")
                continue

            if not userVis.band_size_vals and not userLevel == 3:
                print("No band vals found. Restarting.")
                continue

            print(f"Band values available: {userVis.band_size_vals}")

            modifyArg = "R"
            while modifyArg == "R" and userLevel != 3:
                userBandVal = input("Enter the band value: ")
                if not userBandVal =="":
                    userBandVal = int(userBandVal)
                    if not userBandVal in range(userVis.band_size_vals.get(userBandName)):
                        print("The band value is invalid. Please try again.\n")
                        continue
                else: userBandVal = -1 #default

                userVis.updateArgs(band_val=userBandVal)
                modifyArg = input("Enter R to modify the band value, or any other key to continue: ").capitalize()

            #enter all other params:
            print("Enter the remaining variables: ")
            modifyArg = "R"
            while modifyArg == "R":
                userPolygonCoords = input("Enter the polygon coordinates file (full path): ")
                if not os.path.exists(userPolygonCoords) and  userPolygonCoords != "":
                    print("The polygon file does not exist. Please try again.")
                    continue
                else:
                    polygoncoords = processPolygonFile(userPolygonCoords)

                userScaleLim = input("Enter the max scaling for the colour bar: ")
                if userScaleLim != "":
                    userScaleLim = int(userScaleLim)
                    while userScaleLim < 1:
                        userScaleLim = int(input("\nInvalid number.\nPlease input a valid positive integer: "))
                else: userScaleLim = -1 #default

                userMean = True
                userSpec = False

                if userLevel == 3:
                    #give the option to do mean data visualization if it's level 3
                    userMean = input("Enter Y to process the mean data, any other key to show a single cloud-masked image (not recommended): ").capitalize()
                    userMean = True if userMean == "Y" else False
                elif userLevel == 1: userSpec = True
                elif userLevel == 2:
                    userSpec = input("Enter Y to show the spectral graph, or any other key to show the mapped data: ")
                    userSpec = True if userSpec == "Y" else False

                userShow = True
                userSave = False
                userSave = input("Enter Y to save the image, any other key to show the image only: ").capitalize()
                userSaveDir = ""
                if userSave == "Y":
                    userSave = True
                    userShow = input("Enter Y to show the image, any other key to save the image only: ").capitalize()
                    if userShow != "Y": userShow = False
                    else: userShow = True

                    userSaveDir = input(f"Enter the target save directory. Default is {visSaveDirDefault}: ")

                else: userSave = False

                userVis.updateArgs(polygonCoords=polygoncoords, scale_upper_lim=userScaleLim, saveVis=userSave, showSpec=userSpec, meanData=userMean, visSaveDir=userSaveDir, showVis=userShow)

                modifyArg = input("Enter R to modify the polygon, randomization, scale, or display parameters above. Enter any other key to continue to visualization: ")

            #run visualization
            print("\n=============================\nRunning visualization...\n\n")

            userVis.runVis()

            modifyArg=input("\nBeginning visualization. Press R to restart: ").capitalize