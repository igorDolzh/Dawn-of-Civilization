from CvPythonExtensions import *
from Consts import *
from CoreTypes import *

gc = CyGlobalContext()


class CivList(list):

	def __getitem__(self, index):
		if not isinstance(index, Civ):
			index = Civ(gc.getPlayer(index).getCivilizationType())
		return list.__getitem__(self, index)


class PlayerList(list):

	def __getitem__(self, index):
		if isinstance(index, Civ):
			index = data.dSlots.get(index)
		return list.__getitem__(self, index)


class UnitDict(dict):

	def __getitem__(self, item):
		if isinstance(item, CyUnit):
			return self.__getitem__((item.getOwner(), item.getID()))
		if item not in self:
			self[item] = UnitData()
			return self[item]
		return dict.__getitem__(self, item)
	
	def __setitem__(self, key, value):
		if isinstance(key, CyUnit):
			dict.__setitem__(self, (key.getOwner(), key.getID()), value)
		else:
			dict.__setitem__(self, key, value)
	
	def evict(self):
		for key in self.keys():
			# anything but an (owner, id) pair got here by mistake - a NullPlayer passed as a unit -
			# and cannot be saved, so it goes too
			if not isinstance(key, tuple) or len(key) != 2:
				del self[key]
				continue
			
			iOwner, iID = key
			if not gc.getPlayer(iOwner).getUnit(iID).isExisting():
				del self[key]


class CivData:

	def __init__(self, iCiv):
		self.iCiv = iCiv
		
		self.setup()
	
	def update(self, data):
		self.__dict__.update(data)
		
	def setup(self):
	
		self.iLastTurnAlive = 0
		
		# DynamicCivs
		
		self.iAnarchyTurns = 0
		self.iResurrections = 0
		
		# Rise
		
		self.iGreatGeneralsCreated = 0
		self.iGreatPeopleCreated = 0
		self.iGreatSpiesCreated = 0
		self.iNumUnitGoldenAges = 0
		
		# History
		
		self.bTradingCompanyConquerors = True


class PlayerData:

	def __init__(self, iPlayer):
		self.iPlayer = iPlayer
		
		self.setup()
		
	def update(self, data):
		self.__dict__.update(data)
		
		if self.historicalVictory:
			self.historicalVictory.enable()
		
		if self.religiousVictory:
			self.religiousVictory.enable()

	def setup(self):
	
		# Rise
		
		self.lPreservedWonders = []
		
		# History
		
		self.iColonistsAlreadyGiven = 0
		self.iExplorationTurn = -1
		
		self.colonialAcquisitionCities = []
		
		# Religions
		
		self.iReformationDecision = -1
		
		# AI Wars
		
		self.iAggressionLevel = 0
		
		# Food Imports
		
		# gold spent feeding this player's cities since the last treasury report
		self.iFoodImportSpending = 0
		# carrying capacity this civilization's technology has earned, written as deltas;
		# see Urbanisation
		self.iUrbanFood = 0
		self.iUrbanHealth = 0
		
		# Plague
		
		self.iPlagueCountdown = 0
		
		# Black Death
		
		self.iPrePlaguePopulation = 0
		self.iLabourShortageModifier = 0
		self.iLabourShortageEnd = -1
		self.iSerfdomPenalty = 0
		
		# Revolutions
		
		self.iRevolutionaryPressure = 0
		self.iSocialistPressure = 0
		
		# World Wars
		
		self.iMobilisationModifier = 0
		self.iRevolutionTurn = -1
		self.iSuppressionPenalty = 0

		# Atlantic slave trade

		# gold taken for captives, and the depopulation it cost - supply side
		self.iSlaveTradeIncome = 0
		self.iSlaveTradePenalty = 0
		# abolitionist opinion accumulating against a slaveholding power
		self.iAbolitionPressure = 0
		# the plantation yield modifier currently applied, so it can be written as a delta
		self.iPlantationModifier = 0
		
		# Birth Rate
		
		self.bDemographicTransition = False
		
		self.bFirstContactPlague = False
		
		# Victory
		
		self.historicalGoals = []
		self.religiousGoals = []
		
		self.historicalVictory = None
		self.religiousVictory = None
		
		# Stability
		
		self.iLastTurnAlive = 0
		
		self.resetStability()
		
	def resetStability(self):
		self.iStabilityLevel = iStabilityShaky
		
		self.iTurnsToCollapse = -1
		
		self.iCrisisCountdown = 0
		self.iLastStabilityTurn = 0
		self.iLastStability = 0
		self.iLastDifference = 0
		self.iNumPreviousCities = 0
		self.iBarbarianLosses = 0
		self.iPreviousCommerce = 0
		
		self.lEconomyTrend = []
		self.lHappinessTrend = []
		
		self.dWarTrend = {}
		self.dWarStartTurn = {}
		self.dLastWarSuccess = {}
		
		self.lStabilityCategoryValues = [0, 0, 0, 0, 0]
		
		self.bDomesticCrisis = False
		
	def resetEconomyTrend(self):
		self.lEconomyTrend = []
		
	def resetHappinessTrend(self):
		self.lHappinessTrend = []
		
	def resetWarTrend(self, iEnemy):
		del self.dWarTrend[iEnemy]
	
	def resetWarTrends(self):
		self.dWarTrend = {}
	
	def pushEconomyTrend(self, iValue):
		self.lEconomyTrend.append(iValue)
		if len(self.lEconomyTrend) > 10:
			self.lEconomyTrend.pop(0)
			
	def pushHappinessTrend(self, iValue):
		self.lHappinessTrend.append(iValue)
		
		if len(self.lHappinessTrend) > 10:
			self.lHappinessTrend.pop(0)
			
	def pushWarTrend(self, iEnemy, iValue):
		if iEnemy not in self.dWarTrend:
			self.dWarTrend[iEnemy] = []
		
		self.dWarTrend[iEnemy].append(iValue)
		
		if len(self.dWarTrend[iEnemy]) > 10:
			self.dWarTrend[iEnemy].pop(10)
			
	def getLastDifference(self):
		return -self.iLastDifference
		
	def getLastWarTrend(self, iEnemy):
		lTrend = [x for x in self.dWarTrend[iEnemy] if x != 0]
		if not lTrend:
			return 0
		
		return lTrend[-1]


class UnitData(object):

	def __init__(self):
		self.setup()
	
	def update(self, data):
		self.__dict__.update(data)
	
	def setup(self):
		self.spawn_data = {}
	

class GameData:

	def __init__(self):
		self.setup()
		
	def update(self, data):
		self.__dict__.update(data)
		
		for player in self.players:
			data = player.__dict__.copy()
			player.setup()
			player.update(data)
		
		for civ in self.civs:
			data = civ.__dict__.copy()
			civ.setup()
			civ.update(data)

	def setup(self):
		self.civs = CivList(CivData(i) for i in range(iNumCivs))
		self.players = PlayerList(PlayerData(i) for i in range(gc.getMAX_PLAYERS()))
		
		self.units = UnitDict()
		
		# Slots
		
		self.dSlots = {}
		
		# Rise
		
		self.births = []
		
		self.dFirstContactConquerors = dict((iCiv, False) for iCiv in lBioNewWorld)
		self.dFirstContactMongols = dict((iCiv, True) for iCiv in lMongolCivs)
		self.lTradingCompanyConquerorsTargets = appenddict()
		
		self.iBeforeObserverSlot = -1
		
		self.bAlreadySwitched = False
		self.bUnlimitedSwitching = False
		self.bCheatMode = False
		
		# Religions
		
		self.iSeed = gc.getGame().getSorenRandNum(100, 'random seed')
		
		# Migration

		self.iImmigrationTimer = 1

		# AI Wars
		
		self.iNextTurnAIWar = -1
		
		self.lConquest = [False] * iNumConquests
		
		# Dynamic Civs
		
		self.dCapitalLocations = {}
		
		# Congresses
		
		self.iGlobalWarAttacker = -1
		self.iGlobalWarDefender = -1
		
		# World Wars
		
		self.lWorldWarsFought = []
		
		self.iCongressTurn = -1
		
		# Revolutions
		
		self.iRevolutions = 0
		
		# Civil War
		
		self.lConfederateCities = []
		self.bCivilWarStarted = False
		self.bCivilWarResolved = False
		
		# Terraforming works waiting to be applied, as (x, y, improvement). They cannot be applied
		# when the improvement is built: see Terraforming.onTerraformingWorks.
		self.lTerraformingQueue = []

		# cultivated tiles waiting for their crop, as (x, y); see Cultivation.onCultivation
		self.lCultivationQueue = []

		# Overcrowding
		
		# happiness granted per city to cancel the doubled overcrowding anger, by (x, y);
		# see Overcrowding.relieve
		self.dOvercrowdingRelief = {}

		# Simultaneous Start
		
		# which player is three eras ahead of the world, drawn once; see
		# SimultaneousStart.advancedPlayer
		self.iAdvancedPlayer = -1

		# Grand Alliance
		
		# grievance and industry granted per player, written as deltas; see GrandAlliance
		self.dAllianceResentment = {}
		self.dAllianceProduction = {}
		self.iAllianceConquests = 0
		self.bAllianceDeclared = False
		# turn the advanced civilization last took a city, so the world knows when to stop fighting
		self.iAllianceLastConquest = 0
		# happiness granted while the world is at war with it, written as a delta
		self.iAllianceRelief = 0

		# The invasion: turn the warning began, -1 until it does; see AlienInvasion
		self.iInvasionTurn = -1
		self.iInvasionWave = 0
		self.bInvasionEnded = False

		# The reversal: turn the warning began, -1 until it does; see PoleReversal
		self.iReversalTurn = -1
		self.bReversalDone = False

		self.bNoCongressOption = False
		
		self.dLastClaims = {}
		
		# Plague
		
		self.lGenericPlagueTurns = [-1] * 5
		
		self.bNoPlagues = False
		
		# Food Imports
		
		self.lImportDependentCities = []
		self.iFoodImportReportTimer = 0
		
		# Crusades
		
		self.dCrusadeDecisions = {}
		
		self.bJerusalemFallen = False
		
		self.iHumanRefusedCrusadePenalty = 0
		
		# Stability
		
		self.iHumanStability = 0
		self.iHumanRazePenalty = 0
		
		self.dSecedingCities = appenddict()

		# Barbarians

		self.lTimedConquests = []
		
		self.period_offsets = PeriodOffsets()
		
		self.barbarian_units = {}
		
		# Statistics
		
		self.dUnitsBuilt = {}
		self.dUnitsKilled = {}
		self.dUnitsLost = {}
		self.dBuildingsBuilt = {}
		
		# City Names
		
		self.dRelocatedCities = {}
		self.dRenamedCities = {}
		self.playerRenamed = set()
		
	def timedConquest(self, iPlayer, tPlot):
		self.lTimedConquests.append((iPlayer, tPlot))
		
	def resetHumanStability(self):
		self.iHumanStability = 0
		self.iHumanRazePenalty = 0
		
	def getSecedingCities(self, iPlayer):
		return self.dSecedingCities[iPlayer]
	
	def setSecedingCities(self, iPlayer, secedingCities):
		self.dSecedingCities[iPlayer] = secedingCities
	
	def removeSecedingCities(self, iPlayer):
		del self.dSecedingCities[iPlayer]
		
	def isFirstContactMongols(self, iCiv):
		return self.dFirstContactMongols[iCiv]
		
	def setFirstContactMongols(self, iCiv, bValue):
		self.dFirstContactMongols[iCiv] = bValue
		
	def getStabilityLevel(self, iPlayer):
		return self.players[iPlayer].iStabilityLevel
		
	def setStabilityLevel(self, iPlayer, iValue):
		self.players[iPlayer].iStabilityLevel = iValue

		
data = GameData()