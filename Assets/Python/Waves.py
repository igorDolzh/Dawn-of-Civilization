from Core import *
from RFCUtils import *
from Events import handler

import Logging as log


# A civilization that has outgrown everyone around it meets no resistance from the scripted
# barbarians in Minors, which are sized for the regional powers of their time. These hordes are
# sized for the dominant player instead: they march on its frontier, they grow with its empire, and
# they carry the best weapons its own technology allows, so that a world empire stays a frontier to
# be held rather than a map to be waited out.

WAVES_LOG = "Waves.log"

# no hordes before this year, so the opening centuries play as they always have
iWaveStartYear = -500

# how often a horde can come, before scaling to the game speed
iWaveInterval = 5

# dominance is the player's share of the cities held by the major civilizations
iMinDominance = 30
iMinCities = 8

iMaxHordes = 6
iMaxHordeSize = 16

# how far from a city a horde may gather
iSpawnRadius = 6

lHordeRoles = [iAttack, iCityAttack, iShock, iCounter, iAttack, iSiege]


def dominance(iPlayer):
	iTotal = sum([player(iOther).getNumCities() for iOther in players.major().alive()])
	if iTotal <= 0:
		return 0

	return 100 * player(iPlayer).getNumCities() / iTotal


def isSpawnPlot(plot, city):
	if plot.isWater() or plot.isImpassable() or plot.isCity():
		return False

	if plot.getArea() != city.plot().getArea():
		return False

	if plot.getBirthProtected() >= 0:
		return False

	if units.at(plot):
		return False

	return distance(plot, city) >= 2


def isEdgePlot(plot, iPlayer):
	return plots.surrounding(plot).any(lambda p: p.isWater() or p.getOwner() != iPlayer)


def getSpawnPlot(city, iPlayer):
	# culture carries the borders of an old empire well past its cities, so land outside them is
	# looked for at some distance - and where there is none, because the empire holds the whole
	# landmass, the horde lands on its edge instead: a coast or a border
	nearby = plots.surrounding(city, radius=iSpawnRadius).where(lambda p: isSpawnPlot(p, city))

	outside = nearby.where(lambda p: p.getOwner() != iPlayer)
	if outside:
		return outside.random()

	return nearby.where(lambda p: isEdgePlot(p, iPlayer)).random()


def getHordeUnits(iPlayer, iSize):
	horde = []
	for i in range(iSize):
		iUnit, iUnitAI = getUnitForRole(iPlayer, lHordeRoles[i % len(lHordeRoles)], bUnique=False)
		if iUnit is None:
			iUnit, iUnitAI = getUnitForRole(iPlayer, iAttack, bUnique=False)
		if iUnit is not None:
			horde.append((iUnit, iUnitAI))
	return horde


def spawnHorde(iPlayer, city, plot, iSize, iExperience):
	horde = getHordeUnits(iPlayer, iSize)
	if not horde:
		return 0

	for iUnit, iUnitAI in horde:
		# the barbarian player straight from the DLL: slot(iBarbarian) holds nothing in some games, and
		# player() then answers with a NullPlayer whose every "unit" is the NullPlayer again
		makeUnits(barbarian(), iUnit, plot, 1, iUnitAI).experience(iExperience)

	message(iPlayer, "TXT_KEY_BARBARIAN_WAVE", len(horde), city.getName(), color=iRed, button=infos.unit(horde[0][0]).getButton(), location=plot, force=True)
	return len(horde)


# set again on every load, so each session shows once that the hordes are in play
bAnnounced = False


def announce():
	global bAnnounced
	if bAnnounced:
		return
	bAnnounced = True

	iInterval = max(1, turns(iWaveInterval))
	iNextCheck = turn() + (iInterval - turn() % iInterval) % iInterval
	log.log(WAVES_LOG, "Turn %d: barbarian waves loaded, next check on turn %d", turn(), iNextCheck)
	message(active(), "TXT_KEY_BARBARIAN_WAVES_ACTIVE", iNextCheck - turn(), color=iRed, force=True)


@handler("BeginGameTurn")
def checkBarbarianWaves():
	announce()

	if year() < year(iWaveStartYear):
		return

	if turn() % turns(iWaveInterval) != 0:
		return

	iPlayer = active()
	if not player(iPlayer).isAlive():
		return

	iCities = player(iPlayer).getNumCities()
	if iCities < iMinCities:
		log.log(WAVES_LOG, "Turn %d: no horde, only %d cities", turn(), iCities)
		return

	iDominance = dominance(iPlayer)
	if iDominance < iMinDominance:
		log.log(WAVES_LOG, "Turn %d: no horde, dominance only %d%%", turn(), iDominance)
		return

	# the more of the world is held, the more certain a horde becomes
	if not chance(iDominance):
		log.log(WAVES_LOG, "Turn %d: no horde this time, dominance %d%%", turn(), iDominance)
		return

	iEra = player(iPlayer).getCurrentEra()
	iNumHordes = min(iMaxHordes, 1 + iCities / 12)
	iHordeSize = min(iMaxHordeSize, 4 + iEra + iCities / 8)
	iExperience = 3 + 2 * iEra

	iSpawned = 0
	for city in cities.owner(iPlayer).sample(iCities):
		if iSpawned >= iNumHordes:
			break

		plot = getSpawnPlot(city, iPlayer)
		if plot is not None:
			spawnHorde(iPlayer, city, plot, iHordeSize, iExperience)
			iSpawned += 1

	log.log(WAVES_LOG, "Turn %d: %d of %d hordes of %d units spawned, dominance %d%%", turn(), iSpawned, iNumHordes, iHordeSize, iDominance)
