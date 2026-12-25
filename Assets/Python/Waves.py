from Core import *
from RFCUtils import *
from Events import handler


# A civilization that has outgrown everyone around it meets no resistance from the scripted
# barbarians in Minors, which are sized for the regional powers of their time. These hordes are
# sized for the dominant player instead: they march on its frontier, they grow with its empire, and
# they carry the best weapons its own technology allows, so that a world empire stays a frontier to
# be held rather than a map to be waited out.

# no hordes before this year, so the opening centuries play as they always have
iWaveStartYear = -500

# how often a horde can come, before scaling to the game speed
iWaveInterval = 5

# dominance is the player's share of the cities held by the major civilizations
iMinDominance = 30
iMinCities = 8

iMaxHordes = 6
iMaxHordeSize = 16

lHordeRoles = [iAttack, iCityAttack, iShock, iCounter, iAttack, iSiege]


def dominance(iPlayer):
	iTotal = sum([player(iOther).getNumCities() for iOther in players.major().alive()])
	if iTotal <= 0:
		return 0

	return 100 * player(iPlayer).getNumCities() / iTotal


def isFrontierPlot(plot, city, iPlayer):
	if plot.isWater() or plot.isImpassable() or plot.isCity():
		return False

	if plot.getOwner() == iPlayer:
		return False

	if plot.getArea() != city.plot().getArea():
		return False

	if plot.getBirthProtected() >= 0:
		return False

	if units.at(plot):
		return False

	return distance(plot, city) >= 2


def getSpawnPlot(city, iPlayer):
	return plots.surrounding(city, radius=3).where(lambda p: isFrontierPlot(p, city, iPlayer)).random()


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
		makeUnits(iBarbarian, iUnit, plot, 1, iUnitAI).experience(iExperience)

	message(iPlayer, "TXT_KEY_BARBARIAN_WAVE", len(horde), city.getName(), color=iRed, button=infos.unit(horde[0][0]).getButton(), location=plot, force=True)
	return len(horde)


@handler("BeginGameTurn")
def checkBarbarianWaves():
	if year() < year(iWaveStartYear):
		return

	if turn() % turns(iWaveInterval) != 0:
		return

	iPlayer = active()
	if not player(iPlayer).isAlive():
		return

	iCities = player(iPlayer).getNumCities()
	if iCities < iMinCities:
		return

	iDominance = dominance(iPlayer)
	if iDominance < iMinDominance:
		return

	# the more of the world is held, the more certain a horde becomes
	if not chance(iDominance):
		return

	iEra = player(iPlayer).getCurrentEra()
	iNumHordes = min(iMaxHordes, 1 + iCities / 12)
	iHordeSize = min(iMaxHordeSize, 4 + iEra + iCities / 8)
	iExperience = 3 + 2 * iEra

	frontier = cities.owner(iPlayer).where(lambda city: getSpawnPlot(city, iPlayer) is not None)

	for city in frontier.sample(iNumHordes):
		plot = getSpawnPlot(city, iPlayer)
		if plot is not None:
			spawnHorde(iPlayer, city, plot, iHordeSize, iExperience)
