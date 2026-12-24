#include "HeroLocale.h"

#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"

namespace
{
	struct FEntry
	{
		const TCHAR* English;
		const TCHAR* Chinese;
	};

	const FEntry Entries[] = {
		{ TEXT("The selected powers will be available after leaving the mech (F)."), TEXT("选好的能力会在按 F 下机后生效。") },
		{ TEXT("Telekinesis"), TEXT("念力") },
		{ TEXT("Free Flight"), TEXT("自由飞行") },
		{ TEXT("Gravity Well"), TEXT("重力井") },
		{ TEXT("RANK"), TEXT("等级") },
		{ TEXT("PAUSED"), TEXT("已暂停") },
		{ TEXT("Lighting the city"), TEXT("正在点亮城市") },
		{ TEXT("Press ESC for settings and keys"), TEXT("按 ESC 打开设置与按键") },
		{ TEXT("Press TAB to choose your four powers and your suit"), TEXT("按 TAB 选择四种能力和战甲") },
		{ TEXT("Hold the right mouse button in the air to swing"), TEXT("空中按住鼠标右键可以摆荡") },
		{ TEXT("Resume"), TEXT("继续游戏") },
		{ TEXT("Graphics quality"), TEXT("画质") },
		{ TEXT("Render resolution"), TEXT("渲染分辨率") },
		{ TEXT("Full screen"), TEXT("全屏") },
		{ TEXT("Vertical sync"), TEXT("垂直同步") },
		{ TEXT("Master volume"), TEXT("主音量") },
		{ TEXT("Music volume"), TEXT("音乐音量") },
		{ TEXT("Effects volume"), TEXT("音效音量") },
		{ TEXT("Mouse speed"), TEXT("鼠标灵敏度") },
		{ TEXT("Invert look"), TEXT("反转视角") },
		{ TEXT("Cinematic camera"), TEXT("电影镜头") },
		{ TEXT("Weather"), TEXT("天气") },
		{ TEXT("Language"), TEXT("语言") },
		{ TEXT("Key bindings"), TEXT("按键设置") },
		{ TEXT("Save and quit"), TEXT("保存并退出") },
		{ TEXT("Back"), TEXT("返回") },
		{ TEXT("Press a key"), TEXT("请按键…") },
		{ TEXT("Low"), TEXT("低") },
		{ TEXT("Medium"), TEXT("中") },
		{ TEXT("High"), TEXT("高") },
		{ TEXT("Epic"), TEXT("极高") },
		{ TEXT("Cinematic"), TEXT("电影级") },
		{ TEXT("Custom"), TEXT("自定义") },
		{ TEXT("Changing"), TEXT("自动变化") },
		{ TEXT("Clear"), TEXT("晴") },
		{ TEXT("Rain"), TEXT("雨") },
		{ TEXT("Fog"), TEXT("雾") },
		{ TEXT("Enabled"), TEXT("开") },
		{ TEXT("Disabled"), TEXT("关") },
		{ TEXT("Jump"), TEXT("跳跃") },
		{ TEXT("Sprint"), TEXT("冲刺") },
		{ TEXT("Attack"), TEXT("攻击") },
		{ TEXT("Movement power"), TEXT("移动能力") },
		{ TEXT("Dodge / descend"), TEXT("闪避 / 下降") },
		{ TEXT("Dive"), TEXT("俯冲") },
		{ TEXT("Zip to point"), TEXT("飞荡到点") },
		{ TEXT("Power slot 1"), TEXT("能力槽 1") },
		{ TEXT("Power slot 2"), TEXT("能力槽 2") },
		{ TEXT("Power slot 3"), TEXT("能力槽 3") },
		{ TEXT("Power slot 4"), TEXT("能力槽 4") },
		{ TEXT("Powers and suits"), TEXT("能力与战甲") },
		{ TEXT("Next suit"), TEXT("更换战甲") },
		{ TEXT("Camera view"), TEXT("切换视角") },
		{ TEXT("Board / leave mech"), TEXT("登上 / 离开机甲") },
		{ TEXT("Mech transform"), TEXT("机甲变形") },
		{ TEXT("Skip time"), TEXT("快进时间") },
		{ TEXT("Left Mouse Button"), TEXT("鼠标左键") },
		{ TEXT("Right Mouse Button"), TEXT("鼠标右键") },
		{ TEXT("Middle Mouse Button"), TEXT("鼠标中键") },
		{ TEXT("Space Bar"), TEXT("空格") },
		{ TEXT("Left Shift"), TEXT("左 Shift") },
		{ TEXT("Left Ctrl"), TEXT("左 Ctrl") },
		{ TEXT("Rescue the Captives"), TEXT("解救人质") },
		{ TEXT("Stop the Courier"), TEXT("拦截信使") },
		{ TEXT("Hold the Relay"), TEXT("守住中继站") },
		{ TEXT("Destroy the Colossus"), TEXT("摧毁巨像") },
		{ TEXT("Go to the marker to begin"), TEXT("前往标记处开始任务") },
		{ TEXT("Stand by a cage to open it"), TEXT("靠近牢笼即可打开") },
		{ TEXT("Bring it down before it gets away"), TEXT("在它逃走之前击落它") },
		{ TEXT("Uploading: stay in the ring"), TEXT("上传中：留在光圈内") },
		{ TEXT("Get back inside the ring"), TEXT("回到光圈内") },
		{ TEXT("Bring down the APEX war machine"), TEXT("击倒 APEX 战争机器") },
		{ TEXT("APEX COLOSSUS"), TEXT("APEX 巨像") },
		{ TEXT("MISSION COMPLETE"), TEXT("任务完成") },
		{ TEXT("MISSION FAILED"), TEXT("任务失败") },
		{ TEXT("Lightning Chain"), TEXT("雷链") },
		{ TEXT("Meteor Fall"), TEXT("陨星") },
		{ TEXT("Blade Orbit"), TEXT("环绕光刃") },
		{ TEXT("Aegis"), TEXT("能量护罩") },
		{ TEXT("Frost Nova"), TEXT("冰霜新星") },
		{ TEXT("Lightning leaps from your hand through up to six enemies."), TEXT("闪电从掌心跃出，连续贯穿最多六个敌人。") },
		{ TEXT("Call eight meteors down where you aim."), TEXT("向瞄准的位置召下八颗陨星。") },
		{ TEXT("Seven blades of light circle you for 7 seconds, cutting whoever comes close."), TEXT("七把光刃环绕你 7 秒，切割靠近的敌人。") },
		{ TEXT("Nothing can hurt you for 5 seconds, and enemies are thrown off the dome."), TEXT("5 秒内不受任何伤害，靠近护罩的敌人会被弹开。") },
		{ TEXT("Ice bursts out around you and freezes enemies for 3 seconds."), TEXT("寒冰从四周爆发，冻结敌人 3 秒。") },
		{ TEXT("ELEMENT"), TEXT("元素") },
		{ TEXT("ARMOUR SUITS"), TEXT("战甲") },
		{ TEXT("WORN"), TEXT("已装备") },
		{ TEXT("Click one to put it on, or press B at any time."), TEXT("点击即可换上，也可以随时按 B 切换。") },
		{ TEXT("Balanced. Moves 10% faster."), TEXT("均衡型。移动速度提高 10%。") },
		{ TEXT("Heavy plate: +50% health, much tougher, a little slower."), TEXT("重甲：生命 +50%，防御大增，移动稍慢。") },
		{ TEXT("Powers recharge 30% faster. 10% less health."), TEXT("技能冷却缩短 30%，生命减少 10%。") },
		{ TEXT("Energy returns twice as fast."), TEXT("能量恢复速度翻倍。") },
		{ TEXT("Hits and powers do 35% more damage."), TEXT("普攻和技能伤害提高 35%。") },
		{ TEXT("Bulwark"), TEXT("壁垒") },
		{ TEXT("Phantom"), TEXT("夜影") },
		{ TEXT("Solaris"), TEXT("曜日") },
		{ TEXT("Tempest"), TEXT("风暴") },
		{ TEXT("TAB Powers and suits   B Suit"), TEXT("TAB 技能与战甲   B 换装") },
		{ TEXT("MIND"), TEXT("念力") },
		{ TEXT("MOTION"), TEXT("移动") },
		{ TEXT("Lift an enemy or prop. Repeat to throw, or left-click to slam. Impacts hit nearby enemies."), TEXT("举起敌人或物体，再按投出，左键砸地。撞击波及周围敌人。") },
		{ TEXT("Toggle flight. Space rises, Ctrl descends, Shift boosts."), TEXT("切换飞行。空格上升，Ctrl 下降，Shift 加速。") },
		{ TEXT("Pull enemies and loose objects together for three seconds."), TEXT("在前方形成重力井，持续吸引附近的敌人和物体 3 秒。") },
		{ TEXT("Lifted - repeat to throw | LMB to slam"), TEXT("念力悬浮 · 再按投出  |  左键砸地") },
		{ TEXT("Space up  |  Ctrl down  |  Shift boost"), TEXT("空格上升  |  Ctrl 下降  |  Shift 加速") },
		{ TEXT("VTOL  |  Space / Ctrl altitude  |  Shift boost  |  G unfold"), TEXT("垂直起降  |  空格 / Ctrl 升降  |  Shift 加速  |  G 人形") },
		{ TEXT("Exit"), TEXT("下机") },
		{ TEXT("Mech inbound"), TEXT("机甲正在降落") },
		{ TEXT("Approach the mech"), TEXT("靠近机甲即可登机") },
		{ TEXT("F  Board mech"), TEXT("F  登机") },
		{ TEXT("Boarding"), TEXT("正在登机") },
		{ TEXT("Disembarking"), TEXT("正在下机") },
		{ TEXT("Transforming"), TEXT("变形中") },
		{ TEXT("VTOL cruise"), TEXT("垂直起降战机") },
		{ TEXT("G  Walker     C  View     Shift  Boost"), TEXT("G  人形     C  视角     Shift  加速") },
		{ TEXT("G  VTOL     C  View     Ctrl  Land"), TEXT("G  变形     C  视角     Ctrl  降落") },
		{ TEXT("F  Exit     G  VTOL     C  View"), TEXT("F  下机     G  变形     C  视角") },
		{ TEXT("Summon a mech. F board or exit, C cockpit, G transform."), TEXT("召唤机甲。F 上下机，C 切换座舱，G 变形。") },
		// --- Power menu ---
		{ TEXT("Click a power, then click the key to put it on  -  or point at a power and press Q / E / R / T.     TAB closes."),
			TEXT("点击一个能力，再点击要绑定的按键；或者把鼠标指向能力后直接按 Q / E / R / T。按 TAB 关闭。") },
		{ TEXT("You are transformed: these keys apply again once you change back (V)."), TEXT("当前处于变身状态：变回原形（V）后这些按键才会生效。") },
		{ TEXT("ULTIMATE  -  charged by dealing damage"), TEXT("终极技能 · 造成伤害来充能") },
		{ TEXT("ON WHICH KEY?"), TEXT("绑定到哪个键？") },
		{ TEXT("YOUR KEYS"), TEXT("当前按键") },
		{ TEXT("POWERS"), TEXT("能力") },
		{ TEXT("EMPTY"), TEXT("空") },
		{ TEXT("s cooldown"), TEXT(" 秒冷却") },
		{ TEXT(" energy"), TEXT(" 能量") },

		// --- Powers ---
		{ TEXT("Yank an enemy or a loose object to you."), TEXT("用蛛丝把敌人或散落的物体拉到身边。") },
		{ TEXT("Zip to the enemy ahead and land a flying kick."), TEXT("荡向前方的敌人并踢出一记飞踢。") },
		{ TEXT("Web up the enemies in front so they can't move."), TEXT("用蛛网缠住前方的敌人，让他们无法行动。") },
		{ TEXT("Ultimate. Webs burst out in every direction."), TEXT("终极技能。蛛网向四面八方爆发。") },
		{ TEXT("Freeze everyone and everything but you for 5 seconds."), TEXT("除你之外的一切静止 5 秒。") },
		{ TEXT("Grow into a giant: huge health, smashes and leaps. V to change back."), TEXT("变身巨人：生命大增，能重砸和大跳。按 V 变回。") },
		{ TEXT("Call down a giant mech and pilot it: cannons, missiles, flight. C switches view, V to eject."), TEXT("召唤并驾驶巨型机甲：机炮、导弹、飞行。按 C 切换视角，按 V 弹出。") },
		{ TEXT("Throw a disc that bounces between up to three enemies and returns."), TEXT("掷出能量飞盘，在最多三个敌人之间弹射后飞回。") },
		{ TEXT("Blast everything around you off its feet."), TEXT("把周围的一切震飞。") },
		{ TEXT("Teleport a short way in the direction you move or look."), TEXT("朝移动或注视的方向瞬移一小段距离。") },
		{ TEXT("Fire an energy beam from your palm at the crosshair."), TEXT("从掌心向准星发射能量光束。") },
		{ TEXT("Web Pull"), TEXT("蛛丝拉拽") },
		{ TEXT("Web Dash"), TEXT("蛛丝突进") },
		{ TEXT("Web Bind"), TEXT("蛛网束缚") },
		{ TEXT("Web Burst"), TEXT("蛛网爆发") },
		{ TEXT("Time Stop"), TEXT("时间暂停") },
		{ TEXT("Titan Form"), TEXT("巨人形态") },
		{ TEXT("Giant Mech"), TEXT("巨型机甲") },
		{ TEXT("Energy Disc"), TEXT("能量飞盘") },
		{ TEXT("Shockwave"), TEXT("冲击波") },
		{ TEXT("Blink"), TEXT("瞬移") },
		{ TEXT("Repulsor"), TEXT("能量光束") },
		{ TEXT("Missiles"), TEXT("导弹齐射") },
		{ TEXT("Thrust"), TEXT("推进冲刺") },
		{ TEXT("Shield"), TEXT("能量护盾") },
		{ TEXT("Unibeam"), TEXT("胸口主炮") },
		{ TEXT("Smash"), TEXT("重砸") },
		{ TEXT("Charge"), TEXT("冲撞") },
		{ TEXT("Thunderclap"), TEXT("雷霆一击") },
		{ TEXT("Rage Mode"), TEXT("狂暴") },
		{ TEXT("Paragon"), TEXT("典范") },
		{ TEXT("ENERGY"), TEXT("能量") },
		{ TEXT("WEB"), TEXT("蛛丝") },
		{ TEXT("TIME"), TEXT("时间") },
		{ TEXT("FORM"), TEXT("形态") },

		// --- HUD ---
		{ TEXT("LMB Attack   RMB Move power   Q/E/R/T Powers   TAB Powers and suits   B Suit   V Change back   C View   L Language   N Time of day   CTRL Dodge   X Dive   MMB Web zip"),
			TEXT("左键 攻击   右键 移动能力   Q/E/R/T 能力   TAB 技能与战甲   B 换装   V 变回   C 视角   L 语言   N 时段   CTRL 闪避   X 俯冲   中键 蛛丝飞荡") },
		{ TEXT("Climb or fly to the tallest tower's roof"), TEXT("爬上或飞上最高那栋楼的楼顶") },
		{ TEXT("Use 6 different powers"), TEXT("使用 6 种不同的能力") },
		{ TEXT("TAB to choose"), TEXT("按 TAB 选择") },
		{ TEXT("Travel 3 km"), TEXT("行进 3 公里") },
		{ TEXT("CURRENT OBJECTIVES"), TEXT("当前目标") },
		{ TEXT("Reach the Summit"), TEXT("登上顶峰") },
		{ TEXT("Master Your Powers"), TEXT("掌握你的能力") },
		{ TEXT("Patrol the City"), TEXT("巡视城市") },
		{ TEXT("/!\\  ENEMY ACTIVITY"), TEXT("/!\\ 发现敌人") },
		{ TEXT("APEX UNITS DOWN"), TEXT("已击倒 APEX 单位") },
		{ TEXT("FREE ROAM"), TEXT("自由漫游") },
		{ TEXT("TIME STOPPED"), TEXT("时间静止") },
		{ TEXT("COCKPIT VIEW"), TEXT("座舱视角") },
		{ TEXT("Change back"), TEXT("变回") },
		{ TEXT("HEALTH"), TEXT("生命") },
		{ TEXT("RAGE"), TEXT("怒气") },
		{ TEXT("SPEED"), TEXT("速度") },
		{ TEXT("COMBO"), TEXT("连击") },
		{ TEXT("READY"), TEXT("就绪") },
		{ TEXT("HUMAN"), TEXT("人形") },
		{ TEXT("MECH"), TEXT("机甲") },
		{ TEXT("TITAN"), TEXT("巨人") },
		{ TEXT("WEBBED"), TEXT("被缠住") },
		{ TEXT("Powers"), TEXT("能力") },
		{ TEXT("ALT "), TEXT("高度 ") },

		// --- Status line and move hints ---
		{ TEXT("Hold: web swing  |  Push into walls to climb"), TEXT("按住：蛛丝摆荡  |  顶着墙走可以爬墙") },
		{ TEXT("Hold: charge leap  |  In air: slam down"), TEXT("按住：蓄力大跳  |  空中：下砸") },
		{ TEXT("Toggle flight  |  Space up, Ctrl down, Shift boost"), TEXT("开关飞行  |  空格上升，Ctrl 下降，Shift 加速") },
		{ TEXT("Toggle flight  |  MMB arm cannons  |  X stomp / air slam"), TEXT("开关飞行  |  中键 臂炮  |  X 踩踏 / 空中下砸") },
		{ TEXT("Hold: block (tap just before a hit to parry)  |  Ctrl roll"), TEXT("按住：格挡（被击中前一瞬按下可弹反） |  Ctrl 翻滚") },
		{ TEXT("PERFECT BLOCK!"), TEXT("完美格挡！") },
		{ TEXT("Time stopped"), TEXT("时间静止") },
		{ TEXT("Flying - Boost"), TEXT("飞行 · 加速") },
		{ TEXT("Wall Crawling"), TEXT("爬墙") },
		{ TEXT("Wall Running"), TEXT("墙面奔跑") },
		{ TEXT("Shield Thrown"), TEXT("护盾已掷出") },
		{ TEXT("Assembling"), TEXT("机甲组装中") },
		{ TEXT("Charging"), TEXT("蓄力") },
		{ TEXT("Leaping"), TEXT("大跳") },
		{ TEXT("Airborne"), TEXT("滞空") },
		{ TEXT("Blocking"), TEXT("格挡") },
		{ TEXT("Sprinting"), TEXT("冲刺") },
		{ TEXT("Swinging"), TEXT("摆荡") },
		{ TEXT("Slamming"), TEXT("下砸") },
		{ TEXT("Diving"), TEXT("俯冲") },
		{ TEXT("Flying"), TEXT("飞行") },

		// --- Districts ---
		{ TEXT("LOWER EAST SIDE"), TEXT("下东区") },
		{ TEXT("HARBOR DISTRICT"), TEXT("港口区") },
		{ TEXT("BRIDGE QUARTER"), TEXT("大桥区") },
		{ TEXT("MIDTOWN"), TEXT("中城") },
		{ TEXT("UPTOWN"), TEXT("上城") },
		{ TEXT("THE CITY"), TEXT("城市") },
	};

	bool bLoaded = false;
	bool bChineseNow = true;

	void Load()
	{
		if (bLoaded)
		{
			return;
		}
		bLoaded = true;
		FString Language;
		if (FParse::Value(FCommandLine::Get(), TEXT("Lang="), Language) || GConfig->GetString(TEXT("HeroVerse"), TEXT("Language"), Language, GGameUserSettingsIni))
		{
			bChineseNow = !Language.StartsWith(TEXT("en"), ESearchCase::IgnoreCase);
		}
	}
}

bool HeroLocale::IsChinese()
{
	Load();
	return bChineseNow;
}

void HeroLocale::SetChinese(bool bChinese)
{
	Load();
	bChineseNow = bChinese;
	GConfig->SetString(TEXT("HeroVerse"), TEXT("Language"), bChinese ? TEXT("zh") : TEXT("en"), GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void HeroLocale::Toggle()
{
	SetChinese(!IsChinese());
}

FString HeroLocale::Tr(const FString& English)
{
	if (!IsChinese() || English.Len() < 3)
	{
		return English; // key caps and numbers stay as they are
	}
	for (const FEntry& Entry : Entries)
	{
		if (English.Equals(Entry.English, ESearchCase::IgnoreCase))
		{
			return Entry.Chinese;
		}
	}
	// Lines built with numbers or names in them: swap the phrases we know, longest first so
	// "Time stopped" wins over "TIME".
	static TArray<const FEntry*> ByLength;
	if (ByLength.Num() == 0)
	{
		for (const FEntry& Entry : Entries)
		{
			if (FCString::Strlen(Entry.English) >= 4)
			{
				ByLength.Add(&Entry);
			}
		}
		ByLength.StableSort([](const FEntry& A, const FEntry& B) { return FCString::Strlen(A.English) > FCString::Strlen(B.English); });
	}
	FString Result = English;
	for (const FEntry* Entry : ByLength)
	{
		if (Result.Contains(Entry->English, ESearchCase::IgnoreCase))
		{
			Result = Result.Replace(Entry->English, Entry->Chinese, ESearchCase::IgnoreCase);
		}
	}
	return Result;
}
