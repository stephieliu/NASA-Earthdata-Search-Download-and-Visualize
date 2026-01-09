#necessary imports for accessing NASA Pace data

import earthaccess
import xarray as xr
from xarray.backends.api import open_datatree
import h5netcdf
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as mPolygon
import cartopy.crs as ccrs
import cartopy.io.img_tiles as cimgt
import numpy as np
import os
import sys
from pathlib import Path
import json 
# import argparse #to handle cmd-line arguments
import time
import math
import random
import pandas as pd
import geopandas as gp
from shapely.geometry import MultiPolygon, mapping
from shapely import orient_polygons, Polygon
from datetime import datetime as dt
import logging

#set up logger
FORMAT = '%(asctime)s - %(levelname)s - %(message)s'
logging.basicConfig(level=logging.DEBUG, format=FORMAT, stream=sys.stdout, force=True) #force output to stdout (unbuffered output)
logger = logging.getLogger(__name__) #new logger instance

timeFormat = "%Y-%m-%d\\%H_%M_%S"

#function to ensure the points are listed in CCW order (expected by earthaccess)
def CCWPolyOrient (polyPoints):
    ccw_polypts = Polygon(polyPoints) #convert the list of points to a shapely polygon obj
    ccw_polypts = orient_polygons(ccw_polypts) #use shapely's builtin orientpolygons to ensure exterior points are all ccw, following convention

    # print(ccw_polypts)

    #refill the points list with the reoriented point order
    ccw_polypts = [(pt[0], pt[1]) for pt in ccw_polypts.exterior.coords]

    # print(ccw_polypts)
    return ccw_polypts

class newSearch:
    #search params
    # instrument = "OCI"
    # shortname = "PACE_OCI_L2_BGC_NRT"
    # granule_name = "*"
    # tspan = ("2025-07-01","2025-07-31")
    # # bbox = (0, 0)
    # all_coordPoints = [(-79.389164377509715, 44.580541410530429),(-79.630399119420531, 44.393899620497947),(-79.363681834350132, 44.252917978314095),(-79.134338945913754, 44.478810831068415),(-79.389164377509715, 44.580541410530429)]
    # cloud_cover = (0, 50)
    # search_count = 1 #default to 1

    #first prompt earthaccess login
    #sometimes you get connection issues pretty often here, so try at least 5 times before moving on
    # maxTries = 5
    # connectionSleeptime = 2

    def __init__(
            self,
            instrument: str="",
            keyword: str="",
            level = -1,
            shortname: str="",
            granule_name: str="",
            tspan: tuple =(),
            polyJsonFile: str="",
            cloud_cover: tuple=(),
            search_count: int=-1,
        ):
        #init all params with user args
        self.instrument = instrument
        self.keyword = keyword
        self.level = level #for storing the level of data processing
        self.shortname = shortname
        self.granule_name = granule_name
        self.tspan = tspan
        self.cloud_cover = cloud_cover
        self.search_count = search_count
        self.polyJsonFile = ""

        #store kwargs for search filtering
        self.dataSearchArgs = {}
        self.datasetSearchArgs = {}

        #init all other variables too
        self.all_coordPoints = [] #for storing polynomial file coordinates later
        self.ds_results=[] #for storing all dataset names available for a specified instrument
        self.d_results = [] # for storing data granule names available
        self.ds_shortnames=[] #for storing all data shortnames available for a specified instrument
        self.timestamp = dt.now().strftime(timeFormat)
        self.paths=[] #will store the downloaded file directories
        self.extent = []#to store the display coordinates
        self.maxTries=5 # num times to retry connection if error occurs
        self.connectionSleeptime=2 #wait time before retying connection (in sec)

        if polyJsonFile != "":
            self.getCoordPoints(polyJsonFile)
            self.polyJsonFile = polyJsonFile
        
        #attempt to connect to earthaccess
        for i in range(self.maxTries):
            try:
                self.auth = earthaccess.login(persist=True)
                break
            except Exception as e:
                logger.error(f"Exception in init with message: {e}")

                #handle connection exception by attempting login again
                if(i<self.maxTries):
                    logger.error(f"Attempting to re-establish connection in {self.connectionSleeptime}sec...")
                    time.sleep(self.connectionSleeptime)

        logger.debug("newSearch initialized.")
        
    #method to get coordinates from json file for polygon search
    def getCoordPoints(self, polyJsonFile):
        logger.debug("Fetching polygon coordinates.")

        #read shape file
        try:
            shapef_name = open(polyJsonFile)
            shapef = json.load(shapef_name)
            shapef = shapef["features"]
            shapef_geo = shapef[0]["geometry"] #extract geometry entry

            self.all_coordPoints = [] #make sure the all_coordPoints array is empty

            #IMPORTANT: Notes on the required format for coordinate points file
                #coordpoints must be list in CCW order
                #first coordpoint must be the same as the last point (to form a closed polygon)

            #read tuple coordinate points into the array
            for i in shapef_geo["coordinates"][0][0]:
                x, y = float(i[0]), float(i[1])
                self.all_coordPoints.append((x, y)) #assumes the file is CCW by default, and appends points to the end of the list
            
            #ensure the points are in CCW order
            self.all_coordPoints = CCWPolyOrient(self.all_coordPoints)
        except Exception as e:
            logger.error(f"Exception in getCoordPoints with message: {e}")

    #reset all arguments (like init a new search, but lets us reuse the same object instead)
    def resetArgs(self):
        #init all params with user args
        self.instrument = ""
        self.keyword = ""
        self.level = -1
        self.shortname = ""
        self.granule_name = ""
        self.tspan = ()
        self.cloud_cover = ()
        self.search_count = -1
        self.polyJsonFile = ""

        #store kwargs for search filtering
        self.dataSearchArgs = {}
        self.datasetSearchArgs = {}

        #init all other variables too
        self.all_coordPoints = [] #for storing polynomial file coordinates later
        self.ds_results=[] #for storing all dataset names available for a specified instrument
        self.d_results = [] # for storing data granule names available
        self.ds_shortnames=[] #for storing all data shortnames available for a specified instrument
        self.timestamp = dt.now().strftime(timeFormat)
        self.paths=[] #will store the downloaded file directories
        self.extent = []#to store the display coordinates
        # self.maxTries=5 # num times to retry connection if error occurs
        # self.connectionSleeptime=2 #wait time before retying connection (in sec)

        logger.debug("All search args reset.")

    #search and return all available data shortnames
    def searchDatasets(self):
        logger.debug("Running search_datasets.")
        #search all dataset names
        for i in range(self.maxTries):
            try:
                # ds_results=earthaccess.search_datasets(instrument=self.instrument, keyword=self.keyword)
                self.ds_results=earthaccess.search_datasets(
                    # count=self.search_count,
                    **self.datasetSearchArgs
                )
                break
            except Exception as e:
                logger.error(f"Exception in init with message: {e}")

                #handle connection exception by attempting login again
                if(i<self.maxTries):
                    logger.error(f"Attempting to re-establish connection in {self.connectionSleeptime}sec...")
                    time.sleep(self.connectionSleeptime)

    def searchData(self):
        logger.debug("Running search_data.")
        self.d_results = [] #clear results
        for i in range(self.maxTries):
            try:
                self.d_results = earthaccess.search_data(
                    count=self.search_count,
                    **self.dataSearchArgs
                    # short_name = self.shortname,
                    # granule_name = self.granule_name,
                    # temporal=self.tspan,
                    # polygon=self.all_coordPoints,
                    # cloud_cover=self.cloud_cover,
                    # count=self.search_count,
                )
                break
            except Exception as e:
                logger.error(f"Exception during search_data with message: {e}")
                if(i<self.maxTries):
                    logger.error(f"Attempting to re-establish connection in {self.connectionSleeptime}sec...")
                    time.sleep(self.connectionSleeptime)

    def getShortnames(self):
        self.verifyDatasetSearchArgs()
        self.searchDatasets() #make sure the shortnames list is most updated
        
        self.ds_shortnames = [] #ensure list is empty

        # dsNotFound = True #check that shortname is valid
        for i in self.ds_results:
            summary = i.summary()
            self.ds_shortnames.append(summary["short-name"])
            # if summary["short-name"] == self.shortname:
            #     # dsNotFound=False
            #     self.dataSearchArgs["short_name"] = self.shortname
            #     logger.debug(f"Shortname found.")

        logger.debug(f"List of valid shortnames: {self.ds_shortnames}")
        return self.ds_shortnames

    #method to remove search parameters
    def removeSearchArgs(
            self,
            instrument: str="",
            keyword: str="",
            level: int=-1,
            shortname: str="",
            granule_name: str="",
            tspan: tuple =(),
            polyJsonFile: str="",
            cloud_cover: tuple=(),
            search_count: int=-2,
    ):
        #check if they need to be removed (differ from previous)
        if instrument != "" and instrument != self.instrument:
            self.instrument = instrument
        if keyword != "" and keyword != self.keyword:
            self.keyword = keyword
        if shortname != "" and shortname != self.shortname:
            self.shortname = shortname
            self.level = level
        if granule_name != "" and granule_name != self.granule_name:
            self.granule_name = granule_name
        if tspan and tspan != self.tspan:
            self.tspan = tspan
        if polyJsonFile != "" and polyJsonFile != self.polyJsonFile: 
            self.getCoordPoints(polyJsonFile)
            self.polyJsonFile = polyJsonFile
        if cloud_cover and cloud_cover != self.cloud_cover:
            self.cloud_cover = cloud_cover
        if search_count > -2 and search_count != self.search_count:
            self.search_count = search_count

        #validate search arguments
        self.verifyDatasetSearchArgs()
        logger.debug(f"Verified updated dataset search args: {self.datasetSearchArgs}")

        self.searchDatasets() #update the ds_results to verify new shortnames are valid

        self.verifyDataSearchArgs()
        logger.debug(f"Verified updated data search args: {self.dataSearchArgs}")

    #method to set new search parameters
    def updateSearchArgs(
            self,             
            instrument: str="",
            keyword: str="",
            level: int=-1,
            shortname: str="",
            granule_name: str="",
            tspan: tuple =(),
            polyJsonFile: str="",
            cloud_cover: tuple=(),
            search_count: int=-2,
            clearAllPrevious = False
        ):

        #if clearAllPrevious, then we reset all variables first
        if clearAllPrevious: self.resetArgs()

        #reset stored variables and revalidate the variables
        #store kwargs for search filtering
        self.dataSearchArgs = {}
        self.datasetSearchArgs = {}

        #init all other variables too
        # self.all_coordPoints = [] #for storing polynomial file coordinates later
        # self.ds_results=[] #for storing all dataset names available for a specified instrument
        # self.d_results = [] # for storing data granule names available
        # self.ds_shortnames=[] #for storing all data shortnames available for a specified instrument
        self.timestamp = dt.now().strftime(timeFormat)
        # self.paths=[] #will store the downloaded file directories
        # self.extent = []#to store the display coordinates

        #check if they need to be updated (differ from previous)
        if instrument != "" and instrument != self.instrument:
            self.instrument = instrument
        if keyword != "" and keyword != self.keyword:
            self.keyword = keyword
        if shortname != "" and shortname != self.shortname:
            self.shortname = shortname
            self.level = level
        if granule_name != "" and granule_name != self.granule_name:
            self.granule_name = granule_name
        if tspan and tspan != self.tspan:
            self.tspan = tspan
        if polyJsonFile != "" and polyJsonFile != self.polyJsonFile: 
            self.getCoordPoints(polyJsonFile)
            self.polyJsonFile = polyJsonFile
        if cloud_cover and cloud_cover != self.cloud_cover and self.level > 1: #note: cloudcover sort does not exist for level1 data
            self.cloud_cover = cloud_cover
        if search_count > -2 and search_count != self.search_count:
            self.search_count = search_count

        #validate search arguments
        self.verifyDatasetSearchArgs()
        logger.debug(f"Verified updated dataset search args: {self.datasetSearchArgs}")

        self.searchDatasets() #update the ds_results to verify new shortnames are valid

        self.verifyDataSearchArgs()
        logger.debug(f"Verified updated data search args: {self.dataSearchArgs}")

    #method to handle updating dataSearchArgs and datasetSearchArgs
    def verifyDatasetSearchArgs(self):
        if self.instrument != "": self.datasetSearchArgs['instrument'] = self.instrument

        if self.keyword != "": self.datasetSearchArgs['keyword'] = self.keyword

    def verifyDataSearchArgs(self):
        for i in self.getShortnames():
            if i == self.shortname:
                self.dataSearchArgs["short_name"] = self.shortname
                logger.debug(f"Shortname found.")
        
        logger.debug(f"Valid shortnames: {self.ds_shortnames}")

        #update level according to shortname
        if "_L0" in self.shortname:
            self.level = 0
        elif "_L1" in self.shortname:
            self.level = 1
        elif "_L2" in self.shortname:
            self.level = 2
        elif "_L3" in self.shortname:
            self.level = 3
        else: self.level = -1
        logger.debug(f"Data processing level is {self.level}")

        #set granule_name if it is not empty
        if self.granule_name != "":
            self.dataSearchArgs["granule_name"] = self.granule_name
        
        #set tspan if it is not empty
        if self.tspan:
            self.dataSearchArgs["temporal"] = self.tspan
        
        #set polygon if it is not empty
        if self.all_coordPoints:
            self.dataSearchArgs["polygon"] = self.all_coordPoints

        #check bounds of cloudcover and set if level is > 1
        if self.cloud_cover and self.level > 1:
            if self.cloud_cover[0] < 0: self.cloud_cover[0] = 0
            if self.cloud_cover[1] > 100: self.cloud_cover[1]=100
            self.dataSearchArgs["cloud_cover"] = self.cloud_cover
            logger.debug(f"Cloud cover validated: {self.cloud_cover}")

        #check count is valid
        #defaults to all data
        if self.search_count < 1: self.search_count=-1

    #method to handle downloading data
    def downloadData(self):
        #empty kwargs for search
        self.datasetSearchArgs = {}
        self.dataSearchArgs = {}

        #include existing datasetsearch args
        self.verifyDatasetSearchArgs()
        # if(self.instrument != ""): self.datasetSearchArgs['instrument'] = self.instrument

        # if(self.keyword != ""): self.datasetSearchArgs["keyword"] = self.keyword

        logger.debug(f"Arguments passed to search_dataset: {self.datasetSearchArgs}")

        self.searchDatasets()

        self.verifyDataSearchArgs()

        logger.debug(f"Arguments passed to search_data: {self.search_count}, {self.dataSearchArgs}")

        #send search for all data granules
        self.searchData()
        
        self.paths = [] #clear the paths list

        #download all requested data
        for i in range(self.maxTries):
            try:
                local_downloadFolder = "default" if not self.polyJsonFile.split('.')[0] else self.polyJsonFile.split('.')[0]
                self.paths = earthaccess.download(self.d_results, local_path=f"{local_downloadFolder}\\{self.timestamp}_{self.shortname}")
                break
            except Exception as e:
                logger.error(f"Exception during download with message: {e}")
                if(i<self.maxTries):
                    logger.error(f"Attempting to re-establish connection in {self.connectionSleeptime}sec...")
                    time.sleep(self.connectionSleeptime)

        logger.debug(f"Downloaded {len(self.paths)} data.\nDownloaded data granules: {self.paths}")

#take search params directly from the terminal if running this file directly
if __name__ == "__main__":
    newUserSearch = "R"
    while newUserSearch == "R":
        print("Starting NASA Earthdata Data Search\n\n")
        startSearch = "R"

        downloadFlag = False

        while startSearch == "R":

            downloadFlag = False

            userSearch = newSearch()

            print("New Search Created.\n")

            modifyDSSearch = "R"
            
            print("Please enter search parameters below:\n")

            #dataset search first
            while modifyDSSearch == "R":
                userInstrument = input("Instrument: ")
                userKeyword = input("Keyword: ")
                userSearch.updateSearchArgs(instrument=userInstrument, keyword=userKeyword)
                #print out all available shortnames at this point
                availableShortnames = userSearch.getShortnames()
                print(f"Current available datasets: {availableShortnames}")

                modifyDSSearch = input("Enter R to modify instrument/keyword parameters. Enter any other key to continue: ").capitalize()

            print("Please enter optional data search parameters. Press Enter to skip.")
            

            modifyDSearch = "R"

            while modifyDSearch == "R":
                userShortname = input("Shortname: ")
                #check that shortname is available
                while userShortname not in availableShortnames:
                    if userShortname == "": break
                    print("Shortname unavailable. Please try again.\n")
                    userShortname = input("Shortname: ")
                userSearch.updateSearchArgs(shortname=userShortname)
                
                userGranuleName = input("Granule name filter: ")

                userTspanStart = input("Start time, formatted as yyyy-mm-dd or yyyy-mm: ")
                userTspanEnd = input("End time, formatted as yyyy-mm-dd or yyyy-mm: ")
                userTspan = (userTspanStart, userTspanEnd) if userTspanStart != "" and userTspanEnd != "" else ()

                userPolyJsonFile = input("Polygon geoJSON file (full path): ")
                while not os.path.exists(userPolyJsonFile) and userPolyJsonFile != "":
                    userPolyJsonFile = input("The file does not exist. Please enter the polygon geoJSON file (full path): ")

                #offer cloud coverage filter if the level is > 1
                if userSearch.level > 1:
                    userCloudCoverMin = input("Min cloud coverage (0-99): ")
                    if userCloudCoverMin != "":
                        userCloudCoverMin = int(userCloudCoverMin)

                        while userCloudCoverMin < 0 or userCloudCoverMin > 99:
                            userCloudCoverMin = int(input("The value entered is invalid. Please input the minimum cloud coverage (0-99): "))

                    userCloudCoverMax = input("Max cloud coverage (1-100): ")
                    if userCloudCoverMax != "":
                        userCloudCoverMax = int(userCloudCoverMax)

                        while userCloudCoverMax < userCloudCoverMin or userCloudCoverMax > 100:
                            userCloudCoverMax = int(input("The value entered is invalid. Please input the maximum cloud coverage (0-99): "))
                    
                    userCloudCover = (userCloudCoverMin, userCloudCoverMax) if userCloudCoverMin != "" and userCloudCoverMax != "" else ()

                    userSearch.updateSearchArgs(granule_name=userGranuleName, tspan=userTspan, polyJsonFile=userPolyJsonFile, cloud_cover=userCloudCover)
                
                else:
                    userSearch.updateSearchArgs(granule_name=userGranuleName, tspan=userTspan, polyJsonFile=userPolyJsonFile)

                userSearch.searchData()

                print(f"Granules found: {len(userSearch.d_results)}")

                print(f"Data search result samples: {userSearch.d_results[:10 if len(userSearch.d_results) >10 else len(userSearch.d_results)]}")

                modifyDSearch = input("\nEnter R to modify shortname/granule name/timespan/polygon file/cloud cover parameters. Enter any other key to continue: ").capitalize()

            modifyCount = "R"
            while modifyCount == "R":
                userSearchCount = input("Number of granules to download (-1 for all): ")
                if userSearchCount != "":
                    userSearchCount = int(userSearchCount)
                else: userSearchCount= -2

                userSearch.updateSearchArgs(search_count=userSearchCount)

                modifyCount = input("\nEnter R to modify search count parameter. Enter any other key to continue: ").capitalize()
            
            downloadFlag = True

            startSearch = input(f"\nProceed to download {userSearchCount} data. Enter R to restart search, or any other key to continue.").capitalize()

        if downloadFlag:
            print("\n==============================\nDownloading data...\n")

            userSearch.downloadData()

            print(f"Data downloaded successfully: {userSearch.paths}")

        newUserSearch = input("Enter R to begin a new search, or any other key to exit search: ").capitalize()

    print("User Custom Data Search Finished.")
    exit()