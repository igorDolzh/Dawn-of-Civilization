from Core import *
from RFCUtils import *
from Locations import *
from Resurrection import *

import CityNames as cn

	
def secession(iPlayer, secedingCities):
	data.setSecedingCities(iPlayer, secedingCities)

def secedeCities(iPlayer, secedingCities, bRazeMinorCities = False):
	iNumCities = player(iPlayer).getNumCities()
	if iNumCities <= 0:
		return

	iCiv = civ(iPlayer)
	bComplete = len(secedingCities) == player(iPlayer).getNumCities()
	iArmyPercent = 100 - 100 * len(secedingCities) / iNumCities
	
	if not secedingCities:
		return
	
	if bComplete:
		clearPlague(iPlayer)
	
	# if smaller cities are supposed to be destroyed, do that first
	# but not one that would bring another civilization into the world
	destroyedCities, cededCities = secedingCities.split(lambda city: bRazeMinorCities and canBeRazed(city) and not (bComplete and getAppearanceClaim(city) is not None))
	
	for city in destroyedCities:
		cityPlot = plot(city)
		cn.clearChanges(city)
		player(iBarbarian).disband(city)
		cityPlot.setCulture(iPlayer, 0, True)
		
		# free up ruins for Indraprastha spawn
		if location(cityPlot) == tDelhi:
			cityPlot.setImprovementType(-1)
	
	# determine who has the best claim on each city
	dClaimedCities = appenddict()
	for city in cededCities:
		iClaim = getCityClaim(city, bComplete)
		dClaimedCities[iClaim].append(city)
		
	lMinorCities = dClaimedCities.pop(-1, [])
	
	for iClaimant, claimedCities in dClaimedCities.items():
		# assign cities to living civs
		if player(iClaimant).isExisting():
			for city in claimedCities:
				iClaimantPlayer = slot(iClaimant)
				secedeCity(city, iClaimantPlayer, not bComplete, iArmyPercent)
		
		# if sufficient for resurrection, resurrect civs - in a complete collapse, a single city in their core is enough
		elif isResurrectionPossible() and (canResurrectFromCities(iClaimant, claimedCities) or bComplete and canAppearFromCities(iClaimant, claimedCities, iPlayer)):
			additionalCities = getAdditionalResurrectionCities(iClaimant, secedingCities)
			resurrectionFromCollapse(iClaimant, claimedCities + additionalCities)

			if player(iClaimant).isAlive():
				# a civilization that has now appeared ahead of its date must not be born again on it
				cancelPendingBirth(iClaimant)

				# what breaks away from a collapse is a match for the world, not for its neighbours
				if bComplete:
					grantLeadingTechs(slot(iClaimant))
		
		# else cities go to minors
		else:
			lMinorCities.extend(claimedCities)
			
	# secede remaining cities to minors
	lPossibleMinors = getPossibleMinors(iPlayer)
	for iMinor, minorCities in cities.of(lMinorCities).divide(lPossibleMinors):
		for city in minorCities:
			secedeCity(city, iMinor, not bComplete, iArmyPercent)
	
	# notify for partial secessions
	if not bComplete and player().canContact(iPlayer):
		message(active(), 'TXT_KEY_STABILITY_CITIES_SECEDED', fullname(iPlayer), len(secedingCities))
	
	# prevent collapsing downward spiral
	balanceStability(iPlayer, iStabilityUnstable)

def canBeRazed(city):	
	if city.isHolyCity():
		return False
	
	if city.getNumActiveWorldWonders() > 0:
		return False

	# always raze Harappan, Hittite cities, except holy city
	if city.getCivilizationType() in [iHarappa, iHittites] and city.getOriginalCiv() in [iHarappa, iHittites] and not player(city).isHuman():
		return True
	
	if city.getPopulation() >= 10:
		return False
	
	if city.getCultureLevel() >= 3:
		return False
		
	if city.isCapital():
		return False
	
	if city.at(*tJerusalem):
		return False
	
	closest = closestCity(city, city.getOwner(), same_continent=True)
	if closest and distance(city, closest) <= 2:
		if city.getCultureLevel() <= closest.getCultureLevel() and city.getPopulation() < closest.getPopulation():
			return True
	
	return False

def getCityClaim(city, bCollapse=False):
	iOwner = city.getOwner()
	possibleClaims = players.major().existing().without(iOwner).past_birth().before_fall()

	# claim based on core territory
	coreClaims = possibleClaims.where(lambda p: city.isPlayerCore(p))
	if coreClaims:
		return civ(coreClaims.maximum(lambda p: plot(city).getPlayerSettlerValue(p)))

	# in a complete collapse, core territory of a civilization that is not alive brings it into the world
	if bCollapse:
		iAppearance = getAppearanceClaim(city)
		if iAppearance is not None:
			return iAppearance

	# claim based on original owner, unless lost a long time ago
	iOriginalOwner = possibleClaims.ai().where(city.isOriginalOwner).first()
	if iOriginalOwner is not None:
		if plot(city).getPlayerSettlerValue(iOriginalOwner) > 0:
			if city.getGameTurnPlayerLost(iOriginalOwner) >= turn() - turns(50):
				return civ(iOriginalOwner)
	
	# claim based on culture
	iTotalCulture = plot(city).countTotalCulture()
	cultureClaims = possibleClaims.ai().where(lambda p: iTotalCulture > 0 and 100 * plot(city).getCulture(p) / iTotalCulture >= 75)
	if cultureClaims:
		iCultureClaim = cultureClaims.maximum(lambda p: plot(city).getCulture(p))
		return civ(iCultureClaim)
	
	# claim based on war targets: needs to be winning the war based on war success, not available to human player
	warClaims = possibleClaims.where(lambda p: hasWarClaim(p, city))
	if warClaims:
		iWarClaim = warClaims.maximum(lambda p: team(p).AI_getWarSuccess(team(iOwner).getID()) - team(iOwner).AI_getWarSuccess(team(p).getID()))
		return civ(iWarClaim)
	
	# claim for dead civilisation that can be resurrected
	resurrections = civs.major().before_fall().without(iOwner).where(canRespawn).where(lambda c: city in cities.respawn(c))
	if resurrections:
		return resurrections.maximum(lambda c: (city.isCore(c), plot(city).getSettlerValue(c)))
	
	# holy cities are always assigned to independents
	if city.isHolyCity():
		return iIndependent
	
	return -1

def canAppear(iCiv, iCollapsing):
	"""Whether a collapse may bring iCiv into the world on the spot, dead or not yet born.

	Unlike canRespawn there is no waiting: not the twenty turns since death, not the resurrection
	windows, not the birth date. The only rules kept are the ones about who else is alive, minus the
	empire that is collapsing, since it is about to be gone.
	"""
	# indexes past the DLL's civilization arrays, see lDisabledCivs in Consts
	if iCiv in lDisabledCivs:
		return False

	if player(iCiv).isAlive():
		return False

	if not infos.civ(iCiv).isAIPlayable():
		return False

	# the human waiting in autoplay for their own birth has to get that birth, not this
	if iCiv == civ():
		return False

	if isSuccessionBlocked(iCiv, ignored=[civ(iCollapsing)]):
		return False

	return True

def getAppearanceClaim(city):
	iOwner = city.getOwner()
	appearances = civs.major().without(iOwner).where(lambda c: canAppear(c, iOwner)).where(lambda c: city.isCore(c))
	if not appearances:
		return None

	# a civilization still in its own time before one long gone, then whoever wanted the land most
	return appearances.maximum(lambda c: (year() < year(dFall[c]), plot(city).getSettlerValue(c)))

def canAppearFromCities(iCiv, claimedCities, iCollapsing):
	return canAppear(iCiv, iCollapsing) and any(city.isCore(iCiv) for city in claimedCities)

def grantLeadingTechs(iPlayer):
	"""Give a nation just risen from a collapse every technology of the most advanced civilization.

	doResurrection hands out what half of the nation's tech group and neighbours know, which keeps it
	level with the region it comes back into. That is the wrong measure once one civilization has
	run far ahead: whatever rises from a collapse starts eras behind the leader and is no threat to it.
	"""
	countTechs = lambda p: count(1 for iTech in range(iNumTechs) if team(p).isHasTech(iTech))
	iLeader = players.major().existing().without(iPlayer).maximum(countTechs)
	if iLeader is None:
		return

	for iTech in range(iNumTechs):
		if team(iLeader).isHasTech(iTech) and not team(iPlayer).isHasTech(iTech):
			team(iPlayer).setHasTech(iTech, True, iPlayer, False, False)

def cancelPendingBirth(iCiv):
	for birth in data.births:
		if birth.iCiv == iCiv and not birth.born:
			birth.canceled = True

def hasWarClaim(iPlayer, city):
	pPlayer = player(iPlayer)
	tPlayer = team(pPlayer.getTeam())
	
	iOwner = city.getOwner()
	pOwner = player(iOwner)
	tOwner = team(pOwner.getTeam())
	
	if pPlayer.isHuman():
		return False
	
	if not tPlayer.isAtWar(pOwner.getTeam()):
		return False
	
	if plot(city).getPlayerWarValue(iPlayer) < 4:
		return False
	
	if tPlayer.AI_getAtWarCounter(pOwner.getTeam()) < turns(10):
		return False
	
	if tPlayer.AI_getWarSuccess(pOwner.getTeam()) - tOwner.AI_getWarSuccess(pPlayer.getTeam()) < (autoplay() and 0 or tPlayer.AI_getAtWarCounter(pOwner.getTeam())):
		return False
	
	closest = closestCity(city, owner=iPlayer)
	if not closest:
		return False
	
	# if someone else owns a closer city and are also at war, leave it to them
	if closest.getOwner() != iPlayer and tOwner.isAtWar(closest.getOwner()):
		return False
	

	if distance(city, closest) > 12:
		return False
		
	return True
		
def secedeCity(city, iNewOwner, bRelocate, iArmyPercent):
	# `if not city` does not catch a city that has already been destroyed: the handle stays
	# truthy and only isNone() reports it. That matters because the list of seceding cities is
	# built before any of the flipping starts - cities are razed at the top of secedeCities, a
	# resurrection can take cities that are also queued for a minor below - so by the time a
	# later entry is reached its city may be gone.
	#
	# The test matches _parse_tile's own, since the first thing done with the city is to ask
	# plots.surrounding for its neighbours, and that unpacks _parse_tile's result without
	# checking it. A dead city there reads as "TypeError: unpack non-sequence".
	if not city or city.isNone() or city.getX() < 0:
		return

	name = city.getName()
	iOldOwner = city.getOwner()
	tile = location(city)
	
	if player(iNewOwner).isMinorCiv():
		for iPlayer in players.major().at_war(city):
			if not team(iPlayer).isAtWar(player(iNewOwner).getTeam()):
				team(iPlayer).declareWar(player(iNewOwner).getTeam(), True, WarPlanTypes.WARPLAN_LIMITED)
	
	iNumDefenders = max(2, player(iNewOwner).getCurrentEra()-1)
	lFlippedUnits, lRelocatedUnits = flipOrRelocateGarrison(city, iNumDefenders)
	
	if bRelocate:
		relocateUnitsToCore(city.getOwner(), lRelocatedUnits, iArmyPercent)
	else:
		killUnits(lRelocatedUnits)
	
	flipped_city = completeCityFlip(city, iNewOwner, city.getOwner(), 50, False, True, True)
	
	if flipped_city and civ(iOldOwner) == iToltecs:
		removeBuildings(flipped_city)
	
	if not player(iNewOwner).isMinorCiv():
		flipOrCreateDefenders(iNewOwner, lFlippedUnits, tile, iNumDefenders)
	else:
		killUnits(lFlippedUnits)
	
	if is_minor(iNewOwner):
		message(iOldOwner, 'TXT_KEY_STABILITY_CITY_INDEPENDENCE', name, color=iRed)
	else:
		message(iOldOwner, 'TXT_KEY_STABILITY_CITY_CHANGED_OWNER', name, adjective(iNewOwner), color=iRed)
		
	message(iNewOwner, 'TXT_KEY_STABILITY_CITY_CHANGED_OWNER_US', name, color=iRed)
		
def getPossibleMinors(iPlayer):
	lPossibleMinors = [iIndependent, iIndependent2]

	if gc.getGame().countKnownTechNumTeams(iNationalism) == 0 and civ(iPlayer) in [iMaya, iToltecs, iAztecs, iInca, iMali, iEthiopia, iCongo]:
		lPossibleMinors = [iNative]
		
	elif gc.getGame().getCurrentEra() <= iMedieval:
		lPossibleMinors = [iBarbarian, iIndependent, iIndependent2]
		
	return players.civs(*lPossibleMinors)
	
def balanceStability(iPlayer, iNewStabilityLevel):
	debug("Balance stability: %s", name(iPlayer))

	playerData = data.players[iPlayer]
	
	# set stability to at least the specified level
	setStabilityLevel(iPlayer, max(iNewStabilityLevel, stability(iPlayer)))

	# prevent collapse if they were going to
	playerData.iTurnsToCollapse = -1
	
	# update number of cities so vassals survive losing cities
	playerData.iNumPreviousCities = player(iPlayer).getNumCities()
	
	# reset previous commerce
	playerData.iPreviousCommerce = 0
	
	# reset war, economy and happiness trends to give them a breather
	playerData.resetEconomyTrend()
	playerData.resetHappinessTrend()
	playerData.resetWarTrends()