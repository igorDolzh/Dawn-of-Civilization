# Cultivation and restocking: spreading a crop, a herd or a shoal you already keep onto ground
# or water that will take it.
#
# Not the invention of a resource, the spread of one. You may only sow what you already have
# connected, so this is the same diffusion the mod already models when a civilization group meets
# another (Resources.spreadCivGroupResources) - the potato reaching Europe rather than Europe
# discovering the potato. Without that rule a bronze age European could conjure maize.
#
# One build per element rather than one per resource. Civ4 builds are fixed actions, so a
# "plant corn", "plant wheat" and so on would put a row of mostly greyed-out buttons on the
# worker; instead the ground and the empire's own resources decide between them, which also
# makes the rule visible rather than hiding it behind disabled options. Cultivate is the
# worker's, on grass and plains; Restock is the work boat's, on coast and ocean.
#
# Deferred to BeginGameTurn for the reason Terraforming is: improvementBuilt fires from inside
# CvPlot::setImprovementType, and clearing the marker from there re-enters the function that is
# still running.

from Core import *
from Events import handler, ERROR_LOG

import Resources


### CONSTANTS ###

# What can be cultivated. The test is the improvement that harvests it, which is the game's own
# statement of how a resource is got: a farm, a paddy field, an orchard, a plantation or a pasture
# is something grown or herded, and can therefore be established somewhere new.
#
# That excludes two things an earlier and worse test let in. Salt is worked by a quarry and deer
# by a camp - one is dug out of the ground and the other is hunted, and neither is planted
# whatever a farmer might wish. Both had qualified under "carries +1 health", which describes what
# can be eaten rather than what can be grown, and salt duly began appearing on cultivated fields.
#
# Order only breaks ties now that the rarest held resource is preferred, but it still runs staples
# outward so that a tie resolves to the more ordinary crop.
lCultivable = [
	iCorn, iRice, iWheat, iMillet, iPotato,
	iCitrus, iDates, iOlives, iBanana, iSugar,
	iCow, iSheep, iPig, iCamel,
]

# What can be restocked. There is no bonus class for the sea, so unlike the land list this one is
# a judgement: the marine resources that reproduce, and can therefore be seeded and left to breed.
# Pearls belong here - pearl culture is a real and old industry - and amber does not, being fossil
# resin that washes ashore rather than anything that can be stocked.
lStockable = [iFish, iClam, iCrab, iWhales, iPearls]

# which improvement draws on which list
dWorks = {
	iCultivation: lCultivable,
	iRestocking: lStockable,
}


### TRACE ###

def trace(message):
	"""Write to Logs\\Errors.log.

	Every gate here is silent: an improvement id that does not match, a resource the empire does
	not have, a plot canHaveBonus rejects. Each one ends with nothing on the tile and nothing on
	screen, which is indistinguishable from the handler never running at all.
	"""
	try:
		fileLog(ERROR_LOG, "cultivation: %s\n" % message)
	except:
		pass


### BEGIN IMPROVEMENT BUILT ###

@handler("improvementBuilt")
def onCultivation(iImprovement, x, y):
	"""Record the works; what grew is decided next turn.

	Nothing may touch the plot here. This fires from inside CvPlot::setImprovementType
	(CvPlot.cpp:6389) and clearing the marker would re-enter it on the plot it is halfway through
	updating - the defect that made reclamation take the whole process down.
	"""
	trace("built improvement %d at (%d, %d); cultivation=%d restocking=%d" % (
		iImprovement, x, y, iCultivation, iRestocking))

	if iImprovement in dWorks:
		data.lCultivationQueue.append((x, y, iImprovement))
		trace("queued (%d, %d); queue now %d" % (x, y, len(data.lCultivationQueue)))


@handler("BeginGameTurn")
def processCultivation(iGameTurn):
	"""Decide what grew on each cultivated or restocked tile."""
	queue = data.lCultivationQueue
	data.lCultivationQueue = []

	if queue:
		trace("processing %d queued works" % len(queue))

	for x, y, iImprovement in queue:
		target = plot(x, y)

		# the marker can be gone by now: pillaged, or the tile captured and rebuilt
		if target.getImprovementType() != iImprovement:
			trace("(%d, %d) marker gone: expected %d, found %d" % (
				x, y, iImprovement, target.getImprovementType()))
			continue

		cultivate(target, dWorks[iImprovement])


def cultivate(target, lChoices):
	"""Put a resource on the plot, if the owner keeps one that will live there."""
	iOwner = target.getOwner()
	x, y = location(target)

	# the works are over either way, so the marker goes before anything else can fail
	target.setImprovementType(-1)

	if iOwner < 0:
		return

	trace("(%d, %d) owner=%d terrain=%d feature=%d hills=%s bonus=%d" % (
		x, y, iOwner, target.getTerrainType(), target.getFeatureType(),
		target.isHills(), target.getBonusType(-1)))

	iBonus = choose(target, iOwner, lChoices)
	trace("(%d, %d) chose %d" % (x, y, iBonus))

	if iBonus < 0:
		message(iOwner, 'TXT_KEY_CULTIVATION_BARREN',
			event=InterfaceMessageTypes.MESSAGE_TYPE_MINOR_EVENT,
			color=iRed, location=target)
		return

	# Resources.createResource rather than setBonusType: it keeps the bonus variety art, repairs
	# an improvement the new resource invalidates, and notifies the owner the same way every other
	# resource appearing on the map does
	Resources.createResource(x, y, iBonus, createTextKey='TXT_KEY_CULTIVATION_GREW')


def choose(target, iOwner, lChoices):
	"""The best thing the owner already keeps that this ground or water will support, or -1.

	canHaveBonus is the DLL's own test and covers everything that matters: a bonus already on the
	plot, peaks, hills, the terrain and feature the bonus needs, and latitude. Reimplementing any
	of that in Python would only be a second opinion that could disagree with the first.

	Two passes. The ground gets first say: if anything the empire keeps would grow here on its
	own, that is what is planted, so a grassland becomes corn rather than whatever happens to head
	the list. Only when nothing fits does the ground stop being consulted.

	That second pass is the loose part, and it is deliberate. canHaveBonus enforces the rules that
	decide where a resource appears when the world is generated - terrain, feature, hills,
	latitude - and those describe where a thing arises unaided, not where people can establish it.
	An empire holding only pigs, which want grassland, could otherwise cultivate almost nowhere.

	What survives is the rule that matters: you can only spread what you already have. Without it
	there would be nothing to choose between seven resources and every tile would come out corn.
	"""
	held = holdings(iOwner)
	available = []
	dCount = {}

	for iBonus in lChoices:
		iConnected = player(iOwner).getNumAvailableBonuses(iBonus)
		iHeld = held.get(iBonus, 0)

		trace("  candidate %-3d connected=%-3d held=%-3d natural=%s" % (
			iBonus, iConnected, iHeld, target.canHaveBonus(iBonus, True)))

		if iConnected > 0 or iHeld > 0:
			available.append(iBonus)
			dCount[iBonus] = iConnected + iHeld

	if not available:
		return -1

	fitting = [iBonus for iBonus in available if target.canHaveBonus(iBonus, True)]

	if fitting:
		return rarest(fitting, dCount)

	# Nothing belongs here naturally, so plant it anyway. The one thing not overridden is a
	# resource already on the tile: createResource would replace it without a word, and losing
	# the gold under your feet to a herd of pigs is not a trade anyone asked for.
	if target.getBonusType(-1) >= 0:
		trace("  tile already carries %d, leaving it alone" % target.getBonusType(-1))
		return -1

	iBonus = rarest(available, dCount)
	trace("  nothing fits naturally, planting %d anyway" % iBonus)
	return iBonus


def rarest(lBonuses, dCount):
	"""Whichever of these the empire has least of.

	Order used to decide this, and order is self-reinforcing: plant one wheat and the empire now
	holds wheat, and wheat sits third in the list, so it beat everything after it on every tile
	from then on. The first success chose every cultivation that followed, which is why a player
	reported finding nothing but wheat.

	Counting instead makes each planting argue against the next one of its kind, so a cultivated
	resource becomes less attractive precisely because it succeeded. Ties break on list order,
	which keeps the result deterministic - it must not depend on dictionary iteration, and it must
	not draw from the synced random number generator either.
	"""
	iBest = -1
	iFewest = -1

	for iBonus in lBonuses:
		iCount = dCount.get(iBonus, 0)

		if iBest < 0 or iCount < iFewest:
			iBest, iFewest = iBonus, iCount

	return iBest


def holdings(iOwner):
	"""How many tiles of each resource stand on land this player's cities can reach.

	Counted rather than merely listed, because the count is what stops one resource taking over:
	each planting makes the next of its kind less likely.

	getNumAvailableBonuses is the strict test: it counts the capital's plot group, so a resource
	has to be improved and joined to the capital by road or coast before it registers at all. That
	is the right rule for deciding what you can build with. It is the wrong rule for deciding what
	your farmers know how to grow - a province that has kept sheep for a century does not forget
	them because a road was pillaged, or because the herd sits in a colony across the sea.

	City radii rather than the whole territory: it is a few hundred plots instead of twelve
	thousand, and a resource outside every city's reach is one nobody could improve or use anyway.
	"""
	dBonuses = {}
	seen = set()

	for city in cities.owner(iOwner):
		for i in range(21):
			p = city.getCityIndexPlot(i)

			# getCityIndexPlot returns a null plot where the radius runs off the map
			if not p or p.isNone():
				continue

			tile = location(p)

			# city radii overlap, and a tile counted twice would look twice as common
			if tile in seen:
				continue

			seen.add(tile)
			iBonus = p.getBonusType(-1)

			if iBonus >= 0 and p.getOwner() == iOwner:
				dBonuses[iBonus] = dBonuses.get(iBonus, 0) + 1

	return dBonuses


### AI ###

# The worker AI in the DLL chooses what to build by what the improvement yields, and the
# cultivation marker yields nothing - it is gone the turn after it is finished. So the AI never
# cultivated: the value of the works is the resource that grows afterwards, which the DLL cannot
# see. These turns send its idle workers to do it instead.

# how often each AI considers it, before scaling to the game speed; staggered between players
iAICultivationInterval = 3

# how many works an AI keeps going at once, one for this many cities
iCitiesPerCultivation = 5

# how far an idle worker is sent, in plots
iAICultivationRange = 8


def cultivationBuild():
	return gc.getInfoTypeForString("BUILD_CULTIVATION")


@handler("BeginGameTurn")
def assignAICultivation(iGameTurn):
	"""Send AI workers to cultivate tiles their empire would profit from.

	Only what a human would do with the button: a grassland or plains tile inside a city's reach,
	with no resource, that something the empire already keeps would grow on unaided. The tile may
	be bare or farmed - a farm is rebuilt in a few turns, the resource stays for good - but nothing
	else is given up for it.
	"""
	iBuild = cultivationBuild()
	if iBuild < 0:
		return

	iInterval = max(1, turns(iAICultivationInterval))

	for iPlayer in players.major().alive():
		if player(iPlayer).isHuman():
			continue

		if (iGameTurn + iPlayer) % iInterval != 0:
			continue

		try:
			assignCultivation(iPlayer, iBuild)
		except Exception, e:
			trace("AI cultivation for player %d failed: %s" % (iPlayer, e))


def assignCultivation(iPlayer, iBuild):
	iCities = player(iPlayer).getNumCities()
	if iCities == 0:
		return

	workers = units.owner(iPlayer).where(lambda unit: unit.getUnitAIType() == UnitAITypes.UNITAI_WORKER)
	if not workers:
		trace("player %d: no workers" % iPlayer)
		return

	iOngoing = workers.where(lambda unit: isCultivating(unit, iBuild)).count()
	iWanted = max(1, iCities / iCitiesPerCultivation) - iOngoing
	if iWanted <= 0:
		trace("player %d: %d works already under way" % (iPlayer, iOngoing))
		return

	# Not only idle workers: there are none to be had. The DLL gives a worker its next job in the
	# same turn it finishes the last, so by the start of a turn every one of them is under orders,
	# and waiting for an idle one meant waiting forever. A worker that is reassigned loses nothing
	# but time - the progress on a half-built improvement stays on its plot for whoever comes next.
	free = [unit for unit in workers if unit.getGroup().getNumUnits() == 1 and not isCultivating(unit, iBuild)]
	if not free:
		trace("player %d: no worker free to send" % iPlayer)
		return

	held = holdings(iPlayer)
	available = [iBonus for iBonus in lCultivable if held.get(iBonus, 0) > 0 or player(iPlayer).getNumAvailableBonuses(iBonus) > 0]
	if not available:
		trace("player %d: keeps nothing that can be cultivated" % iPlayer)
		return

	# worked tiles first: a resource there pays from the turn it grows
	targets = sorted(cultivationTargets(iPlayer, available), key=lambda p: not p.isBeingWorked())
	if not targets:
		trace("player %d: no tile to cultivate" % iPlayer)
		return

	iSent = 0
	for target in targets:
		if iWanted <= 0 or not free:
			break

		worker = closestWorker(free, target, iBuild)
		if worker is None:
			continue

		x, y = location(target)
		mission(worker, MissionTypes.MISSION_MOVE_TO, (x, y), iMissionAI=MissionAITypes.MISSIONAI_BUILD, missionAIPlot=target)
		mission(worker, MissionTypes.MISSION_BUILD, iBuild, bAppend=True, iMissionAI=MissionAITypes.MISSIONAI_BUILD, missionAIPlot=target)
		trace("player %d sends worker at (%d, %d) to cultivate (%d, %d)" % (iPlayer, worker.getX(), worker.getY(), x, y))

		free.remove(worker)
		iWanted -= 1
		iSent += 1

	if not iSent:
		trace("player %d: %d tiles to cultivate, but no worker within %d plots can" % (iPlayer, len(targets), iAICultivationRange))


def isCultivating(unit, iBuild):
	group = unit.getGroup()
	for i in range(group.getLengthMissionQueue()):
		if group.getMissionType(i) == MissionTypes.MISSION_BUILD and group.getMissionData1(i) == iBuild:
			return True
	return False


def cultivationTargets(iPlayer, available):
	targets = []
	seen = set()

	for city in cities.owner(iPlayer):
		for i in range(21):
			p = city.getCityIndexPlot(i)

			if not p or p.isNone():
				continue

			tile = location(p)
			if tile in seen:
				continue
			seen.add(tile)

			if p.getOwner() != iPlayer or p.isCity() or p.isWater():
				continue

			if p.getBonusType(-1) >= 0:
				continue

			if p.getImprovementType() not in [-1, iFarm]:
				continue

			if any(p.canHaveBonus(iBonus, True) for iBonus in available):
				targets.append(p)

	return targets


def busyness(unit):
	"""How much is lost by reassigning this worker: nothing if it has no orders, little if it is
	only on its way somewhere, most if it is in the middle of building."""
	group = unit.getGroup()

	if group.getLengthMissionQueue() == 0:
		return 0

	if group.getMissionType(0) in [MissionTypes.MISSION_MOVE_TO, MissionTypes.MISSION_ROUTE_TO]:
		return 1

	return 2


def closestWorker(free, target, iBuild):
	# same landmass rather than a path: the path finder is not reachable from Python, and a worker
	# that cannot get there gives up the move and is back with the DLL on its next turn
	candidates = [unit for unit in free if unit.plot().getArea() == target.getArea() and distance(unit, target) <= iAICultivationRange and unit.canBuild(target, iBuild, False)]
	if not candidates:
		return None

	candidates.sort(key=lambda unit: (busyness(unit), distance(unit, target)))
	return candidates[0]
