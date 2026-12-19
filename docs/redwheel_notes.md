Redwheel notes:
- assume current date is Monday 2026-09-07 based on inventory snapshot
- a reno and columbus (ohio?) plant exist	
- capacity plan doesn't specify a location
	- assume it is the plant

Orders:
- some are fulfilled already

WOS Targets:
- 8 weeks of supply for road bikes, in 2026-2027, increasing to 10 in 2028
- 12 weeks of supply for base mountain bikes
- 15 weeks of supply for carbon mountain bikes


To do:
- map out plants and dealers
- Reno Plant -> Colombus DC -> Dealers
- add some lanes file 
- show data from CSVs in a UI

Data cleansing:
- aggregate everything to weekly level with monday start of week
- filter out fulfilled orders
- if concating two files together, persist the origin file as a "type" column
- use csvs for all inputs and outputs

Allocation:
0. use lanes to build graph network
1. calaculate order by order: (orders first then forecast)
	- recursively check if inventory exists at need location, if more need qty exists,
		check if can be found upstream at dc or plant
2. 

UI:
Name: Bill's Case Study Engine
- home page... select new or existing project
- group into projects (redwheel is one project)
	for each project:
		- home page with map of the supply chain network
		- raw data pages: grouped into orders, inventory, capacity plan and sales forecast
		- have links to cleansed demand (orders + sales forecast), inventory, capacity plan
		- have scenarios pages that shows output of each model that's been run

- run button
	- when clicked gives options of what to run (unconstrained, constrained)
