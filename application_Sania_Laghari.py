# -*- coding: utf-8 -*-
"""
Created on Fri May  2 14:58:45 2025

@author: LENOVO
"""

# Adding Required Libraries
import os
import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import rasterio 
from rasterio import plot
from rasterio.mask import mask
from rasterstats import zonal_stats
import folium
from folium.features import GeoJson, GeoJsonTooltip
from branca.element import Template, MacroElement
import inspect
import seaborn as sns

# This will now work perfectly when you run the whole script (F5)
base_dir = os.path.dirname(os.path.realpath(__file__))
data_dir = os.path.join(base_dir, 'Data')

#Loading Required Vector Data
#Humus Data(Carbon Content Distribution Data)
path1 = os.path.join(data_dir, 'humus1000_ob_v20', 'humus1000_ob_v20.shp')
humus_data = gpd.read_file(path1)
humus_data.plot()
plt.title("Humus Data")
plt.show()

#Top Soil Profiles(Data of top profiles of soil)
path2 = os.path.join(data_dir, 'boart1000_ob_v20', 'boart1000_ob_v20.shp')
topsoil_data = gpd.read_file(path2)
topsoil_data.plot()
plt.title("Topsoil Data")
plt.show()

#Germany administrative boundaries
path3 = os.path.join(data_dir, 'gadm data', 'gadm41_DEU_1.shp')
gadm_data = gpd.read_file(os.path.abspath(path3))
gadm_data.plot()
plt.title("GADM Data")
plt.show()

#Load Raster Data
#Raster Data of Available Water Capacity of Germany
raster_path = os.path.join(data_dir, 'Available Water Capacity', 'NFKWe1000_250.tif')
raster_NFK = rasterio.open(raster_path)
plot.show(raster_NFK)

#Checking the CRS of each vector file
humus_data.crs
topsoil_data.crs
gadm_data.crs

#As we can see that the CRS of the gadm data is different from the CRS of humus data and soil top profile data
#Project the CRS of the gadm data to same CRS as other two files
humus_projected=humus_data.to_crs("EPSG:3034")
topsoil_projected=topsoil_data.to_crs("EPSG:3034")
gadm_projected=gadm_data.to_crs("EPSG:3034")

#Now cheking they have same CRS
print(humus_projected.crs == topsoil_projected.crs == gadm_projected.crs)


#Showing the Area of Lower saxony by using attribute value
lower_saxony = gadm_projected[gadm_projected["VARNAME_1"] == "Lower Saxony"]
lower_saxony.plot()
plt.show()

#Now clipping the humus data, topsoil profile data to lower saxony boundary
hummus_clipped = gpd.clip(humus_data, lower_saxony)
topsoil_clipped = gpd.clip(topsoil_data, lower_saxony)
gadm_clipped = gpd.clip(gadm_projected, lower_saxony)

#Plotting the clipped boudaries
hummus_clipped.plot()
plt.show()

topsoil_clipped.plot()
plt.show()

#Clipping the Available Water capacity raster file to lower saxony boundary
out_image, out_transform = mask(raster_NFK, lower_saxony.geometry, crop=True)
plt.imshow(out_image[0], cmap='gray')  # Use [0] for the first band
plt.show()

#Plotting humus distribution data
humus_value=hummus_clipped.plot(column='GEHALT', legend=True, cmap='YlGn', figsize=(10, 8))
plt.title('Humus Content Distribution')
plt.show(humus_value)

#Renaming columns from topsoil profiles vector file from german to english for better readaiblity 
topsoil_clipped['BODART_GR'] = topsoil_clipped['BODART_GR'].replace({'AbbauflΣchen':'Mining Areas',
                                                                     'GewΣsser':'Water Areas',
                                                                     'Normallehme (ll)': 'Normal Loams',
                                                                     'Lehmsande (ls)':'Clay Sands',
                                                                     'Lehmschluffe (lu)':'Clay Silt',
                                                                     'Moore':'Peat',
                                                                     'Reinsande (ss)':'Pure Sand',
                                                                     'Sandlehme (sl)': 'Sand Loams',
                                                                     'Schlufftone (ut)': 'Silt Clay',
                                                                     'Siedlung':'Settlement',
                                                                     'Tonlehme (tl)':'clay loam',
                                                                     'Watt':'Mud flats'}
 )



#Converting String humus values to float values 
hummus_clipped['GEHALT'] = hummus_clipped['GEHALT'].str.extract(r'(\d+)', expand=False).astype(float)
#Dropping no data values
hummus_clipped = hummus_clipped.dropna(subset=['GEHALT'])

#Combining humus data to top soil data to know which soil profile has how much humus content 
joined_data = gpd.sjoin_nearest(hummus_clipped, topsoil_clipped, how='inner')
#Cross-tabulating humus distribution data with topsoil profile
Humus_soiltop_data = pd.crosstab(joined_data['BODART_GR'], joined_data['GEHALT'])

#Assigning weight scores to humus distribution data
def humus_score(value):
    if value > 30:
        return 3
    elif value > 15:
        return 2
    else:
        return 1

#Applying humus score function to humus data
joined_data['HUMUS_SCORE'] = joined_data['GEHALT'].apply(humus_score)

zonal_avg = joined_data.groupby('BODART_GR')['GEHALT'].mean().sort_values(ascending=False)

# Top 2 best topsoil profiles for agriculture based on average humus content
print("Top 2 topsoil profiles for agriculture (highest humus content):")
print(zonal_avg)

#Find the top topsoil profile based on average humus content
top_profile = zonal_avg.sort_values(ascending=False).head(2)
print(f"Topsoil profile with highest average humus: {top_profile}")
# Filter the joined data to only these top-performing profiles
best_profile_data = joined_data[joined_data['BODART_GR'].isin(top_profile.index)]
# Plot the best topsoil profile by humus content on the map
fig, ax = plt.subplots(figsize=(10, 8))
gadm_clipped.boundary.plot(ax=ax, linewidth=0.8, color='black')
best_profile_data.plot(column='GEHALT', ax=ax, legend=True, cmap='YlOrBr', edgecolor='grey')

colors = {
    top_profile.index[0]: '#d73027',  # Red
    top_profile.index[1]: '#fc8d59',  # Orange
}
#Addition of color column based on soil top profile
best_profile_data['color'] = best_profile_data['BODART_GR'].map(colors)
patches = [mpatches.Patch(color=color, label=profile) for profile, color in colors.items()]
ax.legend(handles=patches, title="Top Soil Profiles")

plt.title("Top 2 Soil Profiles by Humus Content")
plt.axis('off')
plt.tight_layout()
plt.savefig("static_map.png", dpi=300, bbox_inches='tight')
plt.show()




#Violin Plot of Humus Content Distribution by Topsoil Profile
plt.figure(figsize=(12, 6))
sns.violinplot(
    x='BODART_GR',
    y='GEHALT',
    data=joined_data,
    inner='box',
    palette='Set3'
)

plt.title('Humus Content by Topsoil Profile')
plt.xlabel('Topsoil Profile (BODART_GR)')
plt.ylabel('Humus Content (%)')
plt.xticks(rotation=45, ha='right')
plt.grid(True)
plt.tight_layout()
plt.show()


#Zonal statistics of Mean Available Water Capacity
awc_stats = zonal_stats(topsoil_clipped, out_image[0], affine=out_transform, stats=['mean'])
topsoil_clipped['AWC_mean'] = [stat['mean'] for stat in awc_stats]

#Cleaning, removing no data and irrelevant values
valid_topsoil = topsoil_clipped[
    topsoil_clipped['AWC_mean'].notna() &
    np.isfinite(topsoil_clipped['AWC_mean']) &
    (topsoil_clipped['AWC_mean'] > 0) &        # remove 0 or negative
    (topsoil_clipped['AWC_mean'] < 1e5)        # remove unrealistic large values
]

#Grouping mean average water capacity and humus distribution values across topsoil profiles
awc_avg = valid_topsoil.groupby('BODART_GR')['AWC_mean'].mean().round(0).astype(int)
humus_avg = joined_data.groupby('BODART_GR')['GEHALT'].mean().round(0).astype(int)

summary = pd.concat([awc_avg, humus_avg], axis=1).dropna()
summary.columns = ['AWC_mean', 'Humus_mean']
print(summary.sort_values(['Humus_mean', 'AWC_mean'], ascending=False))

#Removing no data, negative and extreme values 
awc_data = topsoil_clipped[
    topsoil_clipped['AWC_mean'].notna() &
    (topsoil_clipped['AWC_mean'] > 0) &
    (topsoil_clipped['AWC_mean'] < 300)  
]

# Violin Plot of Average water capacity per soil profile
plt.figure(figsize=(14, 6))
sns.violinplot(
    x='BODART_GR',
    y='AWC_mean',
    data=awc_data,
    palette='Set3',
    inner='box'
)

plt.title("AWC Mean by Topsoil Profile")
plt.xlabel("Topsoil Profile (BODART_GR)")
plt.ylabel("AWC Mean")
plt.xticks(rotation=45, ha='right')
plt.grid(True)
plt.tight_layout()
plt.show()

# Initialize folium map
map = folium.Map(location=[52.954, 7.789], zoom_start=7, tiles='cartodbpositron', control_scale=True)

#Lower saxony
folium.GeoJson(
    lower_saxony,
    name='lower saxony Boundary',
    style_function=lambda x: {'color': 'black', 'weight': 2, 'fillOpacity': 0.1}
).add_to(map)

color_dict = {
    'Mud flats': '#d73027',   # red
    'Silt Clay': '#fc8d59',   # orange
}
best_profile_data['color'] = best_profile_data['BODART_GR'].map(color_dict)

#Top soil profiles
folium.GeoJson(
   best_profile_data,
    name='Top soil profiles',
    style_function=lambda feature:
    {
        'fillColor': feature['properties']['color'],
        'color': feature['properties']['color'],
        'weight': 1,
        'fillOpacity': 0.6
    },
    tooltip=GeoJsonTooltip(fields=['GEHALT'], aliases=['Humus Content:'])
).add_to(map)


#Adding legend
legend_html = """
{% macro html(this, kwargs) %}
<div style="
    position: fixed;
    bottom: 40px;
    left: 40px;
    width: 150px;
    height: 90px;
    background-color: white;
    border:2px solid grey;
    z-index:9999;
    font-size:14px;
    padding: 10px;
">
<b>Top Soil Profiles</b><br>
<i style="background:#d73027;width:10px;height:10px;float:left;margin-right:6px"></i>Mud flats<br>
<i style="background:#fc8d59;width:10px;height:10px;float:left;margin-right:6px"></i>Silt Clay
</div>
{% endmacro %}
"""
legend = MacroElement()
legend._template = Template(legend_html)
map.get_root().add_child(legend)

#Adding layer control
folium.LayerControl().add_to(map)

#Saving interactive map
interactive_map_path = os.path.join(data_dir, 'interactive_map.html')
map.save(interactive_map_path)

print(f"Interactive map saved to: {interactive_map_path}")
