from app.clients.eternal_return_client import EternalReturnClient
from datetime import datetime

import holidays


## 분석 로직 수행
class AnalysisService:

    def __init__(self):
        self.er_client = EternalReturnClient()

        # 대한민국 공휴일 정보
        self.kr_holidays = holidays.KR()

    ## 랭크게임 데이터 수집
    async def collect_rank_games(
        self,
        nickname: str,
        analysis_count: int | None = 100
    ) -> dict:
        """
        분석할 랭크 전적 횟수를 선택해주세요:
        - 50  : 최근 랭크 50게임
        - 100 : 최근 랭크 100게임
        - 150 : 최근 랭크 150게임
        """

        # 1. 닉네임으로 userId 조회
        user_id = await self.er_client.get_user_id(nickname)

        rank_games = []

        # pagination용 next 값(10게임 이후 다음 게임 id를 입력해야 10게임 넘게 가져올 수 있음)
        next_game_id = None

        # 가장 최근 랭크 게임의 seasonId를 현재 시즌으로 판단
        target_season_id = None


        while True:

            # 2. 경기 목록 한 페이지 조회
            response = await self.er_client.get_games(
                user_id=user_id,
                next_game_id=next_game_id
            )

            games = response.get("userGames", [])

            # 더 이상 경기 데이터가 없으면 종료
            if not games:
                break


            # 이전 시즌 랭크게임을 만났는지 체크
            older_season_found = False


            # 3. 한 페이지의 경기들을 하나씩 검사
            for game in games:

                matching_mode = game.get("matchingMode")

                # 랭크게임이 아니면 무시
                if matching_mode != 3:
                    continue


                season_id = game.get("seasonId")

                # 처음 발견한 랭크게임의 시즌을
                # 현재 분석 대상 시즌으로 지정
                if target_season_id is None:
                    target_season_id = season_id


                # 현재 시즌이 아닌 랭크게임을 발견하면
                # 이전 시즌까지 내려온 것으로 판단
                if season_id != target_season_id:
                    older_season_found = True
                    break


                # 현재 시즌 랭크게임 추가
                rank_games.append(game)


                # 사용자가 요청한 게임 수를 모두 모았으면 종료
                if (
                    analysis_count is not None
                    and len(rank_games) >= analysis_count
                ):
                    return self._build_result(
                        nickname=nickname,
                        user_id=user_id,
                        season_id=target_season_id,
                        requested_count=analysis_count,
                        games=rank_games
                    )


            # 이전 시즌까지 내려왔으면 pagination 종료
            if older_season_found:
                break


            # 4. 다음 페이지 커서 확인
            next_game_id = response.get("next")

            # next가 없다면 마지막 페이지
            if not next_game_id:
                break


        # 요청한 수량보다 실제 게임이 적거나
        # max 조회인 경우 여기까지 내려옴
        return self._build_result(
            nickname=nickname,
            user_id=user_id,
            season_id=target_season_id,
            requested_count=analysis_count,
            games=rank_games
        )

    ## 현재 시즌의 랭크 게임만 분석하도록 하는 함수
    async def collect_current_patch_rank_games(
        self,
        nickname: str
    ) -> dict:
        """
        가장 최신 랭크 경기의
        (seasonId, versionMajor, versionMinor)를 현재 패치로 판단하고,

        동일 패치의 랭크 경기만 수집해서 분석합니다.
        """

        user_id = await self.er_client.get_user_id(nickname)

        current_patch_games = []

        next_game_id = None

        target_season_id = None
        target_version_major = None
        target_version_minor = None

        patch_found = False
        reached_old_patch = False

        # current patch도 최대 150판까지만 분석
        max_games = 150

        while True:

            response = await self.er_client.get_games(
                user_id=user_id,
                next_game_id=next_game_id
            )

            page_games = response.get("userGames", [])

            if not page_games:
                break

            for game in page_games:

                # 랭크가 아니면 무시
                if game.get("matchingMode") != 3:
                    continue

                season_id = game.get("seasonId")
                version_major = game.get("versionMajor")
                version_minor = game.get("versionMinor")

                # ---------------------------------
                # 가장 최신 랭크 경기에서
                # current patch 기준 확정
                # ---------------------------------
                if not patch_found:

                    target_season_id = season_id
                    target_version_major = version_major
                    target_version_minor = version_minor

                    patch_found = True

                # ---------------------------------
                # 현재 패치와 동일한 경기인지 확인
                # ---------------------------------
                is_same_patch = (
                    season_id == target_season_id
                    and version_major == target_version_major
                    and version_minor == target_version_minor
                )

                if is_same_patch:

                    current_patch_games.append(game)

                    if len(current_patch_games) >= max_games:
                        reached_old_patch = True
                        break

                else:
                    # 최신 → 과거 순서로 조회하고 있으므로
                    # 다른 랭크 패치를 만났다면 여기서 끝
                    reached_old_patch = True
                    break

            if reached_old_patch:
                break

            next_game_id = response.get("next")

            if not next_game_id:
                break

        return self._build_current_patch_result(
            nickname=nickname,
            user_id=user_id,
            season_id=target_season_id,
            version_major=target_version_major,
            version_minor=target_version_minor,
            games=current_patch_games
        )


    

    ## 
    def _build_result(
        self,
        nickname: str,
        user_id: str,
        season_id: int | None,
        requested_count: int | None,
        games: list
    ) -> dict:
        """
        수집한 경기 정보와 분석 결과를 응답 형태로 변환합니다.
        """

        return {
            "nickname": nickname,
            "userId": user_id,
            "seasonId": season_id,
            "requestedGameCount": requested_count,
            "analyzedGameCount": len(games),

            # 전체 경기 종합 지표
            "summary": self._calculate_metrics(games),

            # 시간대별 분석
            "timeSlotAnalysis": self._analyze_time_slots(games),

            # 평일 / 주말·공휴일 + 시간대 분석
            "timeSlotDayTypeAnalysis":
                self._analyze_time_slots_by_day_type(games),

            # 아쉬웠던 경기 TOP 3
            "disappointingGames":
                self._find_disappointing_games(
                    games,
                    limit=3
            ),

            # 개발 중이라 원본 경기 유지
            "games": games,
        }


    ## 현재시즌 게임 응당 생성 함수
    def _build_current_patch_result(
        self,
        nickname: str,
        user_id: str,
        season_id: int | None,
        version_major: int | None,
        version_minor: int | None,
        games: list
    ) -> dict:

        game_count = len(games)

        sample_status = self._get_current_patch_sample_status(
            game_count
        )

        sample_warning = self._get_current_patch_sample_warning(
            game_count
        )

        return {
            "nickname": nickname,
            "userId": user_id,

            "scope": "current_patch",

            "currentPatch": {
                "seasonId": season_id,
                "versionMajor": version_major,
                "versionMinor": version_minor,
            },

            "analyzedGameCount": game_count,

            "sampleStatus": sample_status,
            "sampleWarning": sample_warning,

            "summary": self._calculate_metrics(games),

            "timeSlotAnalysis":
                self._analyze_time_slots(games),

            "timeSlotDayTypeAnalysis":
                self._analyze_time_slots_by_day_type(games),

            "disappointingGames":
                self._find_disappointing_games(
                    games,
                    limit=3
                ),

            # 개발 중에만 유지
            "games": games,
        }


    ## current patch 표본 성태 추가 함수
    def _get_current_patch_sample_status(
        self,
        game_count: int
    ) -> str:

        if game_count == 0:
            return "no_data"

        if game_count < 10:
            return "very_low"

        if game_count < 20:
            return "low"

        if game_count < 30:
            return "limited"

        return "normal"

    ## 분석 결과가 30게임 미만이여도 참고용으로 보여줄 수 있도록 사용자에게 안내하기 위한 함수
    def _get_current_patch_sample_warning(
        self,
        game_count: int
    ) -> str | None:

        if game_count == 0:
            return "현재 패치의 랭크게임 기록이 없습니다."

        if game_count < 10:
            return (
                "현재 패치의 경기 수가 매우 적습니다. "
                "분석 결과는 참고용으로만 확인해주세요."
            )

        if game_count < 30:
            return (
                "현재 패치의 표본이 30판 미만입니다. "
                "시간대별 결과가 실제 성향과 다를 수 있습니다."
            )

        return None


    ### api 에서 내려온 시점의 시간대를 변환해주는 함수
    def _parse_start_datetime(self, start_dtm: str) -> datetime:
        """
        Eternal Return API의 startDtm 문자열을
        Python datetime 객체로 변환합니다.

        예:
        2026-09-26T16:33:59.059+0900
        """

        return datetime.strptime(
            start_dtm,
            "%Y-%m-%dT%H:%M:%S.%f%z"
        )

    
    def _get_time_slot(self, game_datetime: datetime) -> str:
        """
        게임 시작 시간을 3시간 단위 구간으로 분류합니다.
        """

        hour = game_datetime.hour

        slot_start = (hour // 3) * 3
        slot_end = slot_start + 3

        return f"{slot_start:02d}-{slot_end:02d}"


    def _get_day_type(self, game_datetime: datetime) -> str:
        """
        게임 날짜를 평일 / 주말·공휴일로 분류하여 분석합니다.
        """

        game_date = game_datetime.date()

        # 토요일(5), 일요일(6)
        if game_datetime.weekday() >= 5:
            return "weekend_or_holiday"

        # 대한민국 공휴일
        if game_date in self.kr_holidays:
            return "weekend_or_holiday"

        return "weekday"

    ## 공통 지표 계산 함수
    def _calculate_metrics(self, games: list) -> dict:
        """
        여러 분석에서 공통으로 사용하는 경기 지표를 계산합니다.

        - 총 RP
        - 평균 RP
        - 평균 순위
        - 1위 횟수 / 비율
        - TOP3 횟수 / 비율
        - 평균 플레이어 피해량
        """

        game_count = len(games)

        if game_count == 0:
            return {
                "gameCount": 0,
                "totalRpGain": 0,
                "averageRpGain": None,
                "averageRank": None,

                "firstPlaceCount": 0,
                "firstPlaceRate": None,

                "top3Count": 0,
                "top3Rate": None,

                "averageDamage": None,

                # 기존 프론트 호환용
                "winCount": 0,
                "winRate": None,
            }

        # RP
        total_rp_gain = sum(
            game.get("mmrGain", 0) or 0
            for game in games
        )

        average_rp_gain = total_rp_gain / game_count

        # 평균 순위
        ranks = [
            game.get("gameRank")
            for game in games
            if game.get("gameRank") is not None
        ]

        average_rank = (
            sum(ranks) / len(ranks)
            if ranks
            else None
        )

        # 1위
        first_place_count = sum(
            1
            for game in games
            if game.get("gameRank") == 1
        )

        first_place_rate = (
            first_place_count / game_count
        ) * 100

        # TOP3
        top3_count = sum(
            1
            for game in games
            if (
                game.get("gameRank") is not None
                and game.get("gameRank") <= 3
            )
        )

        top3_rate = (
            top3_count / game_count
        ) * 100

        # 플레이어에게 준 피해량
        total_damage = sum(
            game.get("damageToPlayer", 0) or 0
            for game in games
        )

        average_damage = total_damage / game_count

        return {
            "gameCount": game_count,

            "totalRpGain": total_rp_gain,
            "averageRpGain": round(average_rp_gain, 2),

            "averageRank": (
                round(average_rank, 2)
                if average_rank is not None
                else None
            ),

            "firstPlaceCount": first_place_count,
            "firstPlaceRate": round(first_place_rate, 2),

            "top3Count": top3_count,
            "top3Rate": round(top3_rate, 2),

            "averageDamage": round(average_damage, 2),

            # 기존 프론트에서 winRate를 쓰고 있으므로
            # 당분간 호환용으로 유지
            "winCount": first_place_count,
            "winRate": round(first_place_rate, 2),
        }


    ## 시간대별 RP 분석 함수
    def _analyze_time_slots(self, games: list) -> list:
        """
        랭크게임을 3시간 단위 시간대로 나누고
        각 시간대별 성과를 집계합니다.
        """

        time_slots = {
            "00-03": [],
            "03-06": [],
            "06-09": [],
            "09-12": [],
            "12-15": [],
            "15-18": [],
            "18-21": [],
            "21-24": [],
        }

        # 경기들을 시간대별로 분류
        for game in games:

            start_dtm = game.get("startDtm")

            if not start_dtm:
                continue

            game_datetime = self._parse_start_datetime(start_dtm)
            time_slot = self._get_time_slot(game_datetime)

            time_slots[time_slot].append(game)

        results = []

        # 각 시간대 통계 계산
        for time_slot, slot_games in time_slots.items():

            metrics = self._calculate_metrics(slot_games)

            results.append({
                "timeSlot": time_slot,

                **metrics,

                "sampleStatus": self._get_sample_status(
                    len(slot_games)
                ),
            })

        return results


    ## 표본 보정 함수

    def _get_sample_status(self, game_count: int) -> str:
        """
        개별 시간대의 표본 상태를 반환합니다.
        """

        # 랭크게임 0판
        if game_count == 0:
            return "no_data"

        # 게임 3판 이하(포본 매우 부족)
        if game_count < 3:
            return "very_low"

        # 게임 5게임 미만(표본 부족)
        if game_count < 5:
            return "low"

        return "normal"


    ## 시간대별로 평일 / 주말, 공휴일 구분해서 RP 통계 계산
    def _analyze_time_slots_by_day_type(self, games: list) -> list:
        """
        시간대별로 평일 / 주말·공휴일을 구분해서
        성과 지표를 계산합니다.
        """

        groups = {}

        for game in games:

            start_dtm = game.get("startDtm")

            if not start_dtm:
                continue

            game_datetime = self._parse_start_datetime(start_dtm)

            time_slot = self._get_time_slot(game_datetime)
            day_type = self._get_day_type(game_datetime)

            key = (time_slot, day_type)

            if key not in groups:
                groups[key] = []

            groups[key].append(game)

        results = []

        for (time_slot, day_type), group_games in groups.items():

            metrics = self._calculate_metrics(group_games)

            results.append({
                "timeSlot": time_slot,
                "dayType": day_type,

                **metrics,

                "sampleStatus": self._get_sample_status(
                    len(group_games)
                ),
            })

        return results



    ##### 아래부턴 상대적 지표 계산하여 아쉬웠던 판 뽑아주는 로직들

    def _get_percentile_rank(
        self,
        value: float,
        values: list[float]
    ) -> float:
        """
        해당 값이 전체 값 중 어느 정도 위치인지 0~1 사이로 반환합니다.

        예:
        0.90 -> 상위 약 10%
        0.75 -> 상위 약 25%
        0.50 -> 중앙 정도
        """

        if not values:
            return 0.0

        lower_or_equal_count = sum(
            1
            for item in values
            if item <= value
        )

        return lower_or_equal_count / len(values)


    ### 유저별로 아쉬웠던 판 분석 함수
    def _find_disappointing_games(
        self,
        games: list,
        limit: int = 3
    ) -> list:
        """
        교전 성과는 좋았지만
        순위 또는 RP 결과가 좋지 않았던 경기를 찾습니다.

        전적 검색을 요청한 유저 개인의 경기들 안에서 상대평가합니다.
        """

        if not games:
            return []

        # 비교 기준을 만들기 위한 전체 경기 데이터
        team_kills = [
            game.get("teamKill", 0) or 0
            for game in games
        ]

        player_kills = [
            game.get("playerKill", 0) or 0
            for game in games
        ]

        assists = [
            game.get("playerAssistant", 0) or 0
            for game in games
        ]

        damages = [
            game.get("damageToPlayer", 0) or 0
            for game in games
        ]

        rp_gains = [
            game.get("mmrGain", 0) or 0
            for game in games
        ]

        candidates = []

        for game in games:

            team_kill = game.get("teamKill", 0) or 0
            player_kill = game.get("playerKill", 0) or 0
            assist = game.get("playerAssistant", 0) or 0
            damage = game.get("damageToPlayer", 0) or 0

            rp_gain = game.get("mmrGain", 0) or 0
            game_rank = game.get("gameRank")

            if game_rank is None:
                continue

            # -------------------------
            # 1. 교전 지표 상대평가
            # -------------------------

            team_kill_percentile = self._get_percentile_rank(
                team_kill,
                team_kills
            )

            player_kill_percentile = self._get_percentile_rank(
                player_kill,
                player_kills
            )

            assist_percentile = self._get_percentile_rank(
                assist,
                assists
            )

            damage_percentile = self._get_percentile_rank(
                damage,
                damages
            )

            # 교전 기여도
            #
            # teamKill     35%
            # 개인 Kill    25%
            # Damage       25%
            # Assist       15%
            combat_score = (
                team_kill_percentile * 0.35
                + player_kill_percentile * 0.25
                + damage_percentile * 0.25
                + assist_percentile * 0.15
            )

            # -------------------------
            # 2. RP 결과가 얼마나 아쉬운지
            # -------------------------

            rp_percentile = self._get_percentile_rank(
                rp_gain,
                rp_gains
            )

            # RP가 낮을수록 1에 가까움
            rp_badness = 1 - rp_percentile

            # 1등 = 0
            # 8등 = 1
            rank_badness = min(
                max(
                    (game_rank - 1) / 7,
                    0
                ),
                1
            )

            # RP 결과를 조금 더 중요하게 평가
            outcome_badness = (
                rp_badness * 0.65
                + rank_badness * 0.35
            )

            # -------------------------
            # 3. 후보 조건
            # -------------------------

            # 교전 지표가 어느 정도 높아야 함
            if combat_score < 0.65:
                continue

            # 결과도 어느 정도 아쉬워야 함
            if outcome_badness < 0.50:
                continue

            # TOP3인데 정상적으로 점수를 많이 받은 판은
            # "아쉬웠던 판"으로 볼 이유가 적음
            if game_rank <= 3 and rp_gain > 0:
                continue

            # 두 조건이 모두 높아야 점수가 크게 나오도록 곱셈
            disappointment_score = (
                combat_score
                * outcome_badness
                * 100
            )

            reasons = []

            if combat_score >= 0.65:
                reasons.append(
                    "교전 지표가 전반적으로 높음"
                )

            if team_kill_percentile >= 0.75:
                reasons.append("팀 킬 상위 25%")

            if player_kill_percentile >= 0.75:
                reasons.append("개인 킬 상위 25%")

            if damage_percentile >= 0.75:
                reasons.append("플레이어 피해량 상위 25%")

            if assist_percentile >= 0.75:
                reasons.append("어시스트 상위 25%")

            if rp_gain < 0:
                reasons.append("RP 손실")

            elif rp_badness >= 0.75:
                reasons.append("RP 획득량 하위 25%")

            if game_rank >= 5:
                reasons.append("낮은 최종 순위")

            candidates.append({
                "gameId": game.get("gameId"),
                "startDtm": game.get("startDtm"),

                "characterNum": game.get("characterNum"),

                "gameRank": game_rank,
                "rpGain": rp_gain,

                "playerKill": player_kill,
                "playerAssistant": assist,
                "teamKill": team_kill,
                "damageToPlayer": damage,

                "combatScore": round(
                    combat_score * 100,
                    2
                ),

                "outcomeBadnessScore": round(
                    outcome_badness * 100,
                    2
                ),

                "disappointmentScore": round(
                    disappointment_score,
                    2
                ),

                "reasons": reasons
            })

        # 아쉬움 점수가 높은 경기부터 정렬
        candidates.sort(
            key=lambda game: game["disappointmentScore"],
            reverse=True
        )

        return candidates[:limit]


analysis_service = AnalysisService()