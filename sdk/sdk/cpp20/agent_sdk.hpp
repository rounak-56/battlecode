#pragma once

#include <cerrno>
#include <array>
#include <climits>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <functional>
#include <initializer_list>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unistd.h>
#include <type_traits>
#include <variant>
#include <vector>

#include <nlohmann/json.hpp>

namespace deadlock {
using Json = nlohmann::json;
constexpr std::size_t kMaxLineBytes = 65'536;
constexpr std::size_t kMaxResponseBytes = 16'384;
constexpr const char* kProtocolFdEnv = "DEADLOCK_PROTOCOL_FD";

enum class UnitKind { Strider, Bulwark, Hunter };
inline void to_json(Json& j, UnitKind value) {
    switch (value) {
        case UnitKind::Strider: j = "STRIDER"; return;
        case UnitKind::Bulwark: j = "BULWARK"; return;
        case UnitKind::Hunter: j = "HUNTER"; return;
    }
    throw std::invalid_argument("invalid unit kind");
}
inline void from_json(const Json& j, UnitKind& value) {
    const auto name = j.get<std::string>();
    if (name == "STRIDER") value = UnitKind::Strider;
    else if (name == "BULWARK") value = UnitKind::Bulwark;
    else if (name == "HUNTER") value = UnitKind::Hunter;
    else throw std::invalid_argument("invalid unit kind");
}

enum class TerrainKind { Wall, FluxWell, ControlRelay };
inline void to_json(Json& j, TerrainKind value) {
    switch (value) {
        case TerrainKind::Wall: j = "WALL"; return;
        case TerrainKind::FluxWell: j = "FLUX_WELL"; return;
        case TerrainKind::ControlRelay: j = "CONTROL_RELAY"; return;
    }
    throw std::invalid_argument("invalid terrain kind");
}
inline void from_json(const Json& j, TerrainKind& value) {
    const auto name = j.get<std::string>();
    if (name == "WALL") value = TerrainKind::Wall;
    else if (name == "FLUX_WELL") value = TerrainKind::FluxWell;
    else if (name == "CONTROL_RELAY") value = TerrainKind::ControlRelay;
    else throw std::invalid_argument("invalid terrain kind");
}

enum class TelegraphKind { Pulse, Seal, Corrupt, Hunt };
inline void to_json(Json& j, TelegraphKind value) {
    switch (value) {
        case TelegraphKind::Pulse: j = "PULSE"; return;
        case TelegraphKind::Seal: j = "SEAL"; return;
        case TelegraphKind::Corrupt: j = "CORRUPT"; return;
        case TelegraphKind::Hunt: j = "HUNT"; return;
    }
    throw std::invalid_argument("invalid telegraph kind");
}
inline void from_json(const Json& j, TelegraphKind& value) {
    const auto name = j.get<std::string>();
    if (name == "PULSE") value = TelegraphKind::Pulse;
    else if (name == "SEAL") value = TelegraphKind::Seal;
    else if (name == "CORRUPT") value = TelegraphKind::Corrupt;
    else if (name == "HUNT") value = TelegraphKind::Hunt;
    else throw std::invalid_argument("invalid telegraph kind");
}

struct Coord {
    std::uint8_t x;
    std::uint8_t y;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE(Coord, x, y)

template <typename T>
inline void get_optional_field(const Json& j, const char* key, std::optional<T>& value) {
    const auto& field = j.at(key);
    if (field.is_null()) value.reset();
    else value = field.get<T>();
}

struct UnitObservation {
    std::uint16_t id;
    std::optional<std::uint8_t> team_id;
    UnitKind kind;
    std::uint8_t x;
    std::uint8_t y;
    std::int16_t hp;
    bool immune;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(UnitObservation, id, team_id, kind, x, y, hp, immune)
inline void from_json(const Json& j, UnitObservation& value) {
    j.at("id").get_to(value.id);
    get_optional_field(j, "team_id", value.team_id);
    j.at("kind").get_to(value.kind);
    j.at("x").get_to(value.x);
    j.at("y").get_to(value.y);
    j.at("hp").get_to(value.hp);
    j.at("immune").get_to(value.immune);
}

struct TeamObservation {
    std::uint8_t id;
    std::uint8_t flux;
    std::vector<UnitObservation> units;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE(TeamObservation, id, flux, units)

struct TerrainObservation {
    std::uint8_t x;
    std::uint8_t y;
    TerrainKind kind;
    std::optional<std::uint8_t> object_id;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(TerrainObservation, x, y, kind, object_id)
inline void from_json(const Json& j, TerrainObservation& value) {
    j.at("x").get_to(value.x);
    j.at("y").get_to(value.y);
    j.at("kind").get_to(value.kind);
    get_optional_field(j, "object_id", value.object_id);
}

struct WellObservation {
    std::uint8_t id;
    Coord position;
    bool charged;
    std::optional<std::uint16_t> available_from_tick;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(WellObservation, id, position, charged, available_from_tick)
inline void from_json(const Json& j, WellObservation& value) {
    j.at("id").get_to(value.id);
    j.at("position").get_to(value.position);
    j.at("charged").get_to(value.charged);
    get_optional_field(j, "available_from_tick", value.available_from_tick);
}

struct RelayObservation {
    std::uint8_t id;
    std::uint8_t x;
    std::uint8_t y;
    std::optional<std::uint8_t> owner_team_id;
    bool contested;
    bool corrupted;
    std::uint8_t uncontested_owner_ticks;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(RelayObservation, id, x, y, owner_team_id, contested, corrupted, uncontested_owner_ticks)
inline void from_json(const Json& j, RelayObservation& value) {
    j.at("id").get_to(value.id);
    j.at("x").get_to(value.x);
    j.at("y").get_to(value.y);
    get_optional_field(j, "owner_team_id", value.owner_team_id);
    j.at("contested").get_to(value.contested);
    j.at("corrupted").get_to(value.corrupted);
    j.at("uncontested_owner_ticks").get_to(value.uncontested_owner_ticks);
}

struct WardenTelegraph {
    TelegraphKind kind;
    std::uint16_t starts_at_tick;
    std::uint16_t ends_after_tick;
    std::optional<Coord> center;
    std::optional<std::uint8_t> relay_id;
    std::vector<Coord> tiles;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(WardenTelegraph, kind, starts_at_tick, ends_after_tick, center, relay_id, tiles)
inline void from_json(const Json& j, WardenTelegraph& value) {
    j.at("kind").get_to(value.kind);
    j.at("starts_at_tick").get_to(value.starts_at_tick);
    j.at("ends_after_tick").get_to(value.ends_after_tick);
    get_optional_field(j, "center", value.center);
    get_optional_field(j, "relay_id", value.relay_id);
    j.at("tiles").get_to(value.tiles);
}

struct ContractionStep {
    std::uint16_t warning_at_tick;
    std::uint16_t starts_at_tick;
    std::uint8_t safe_radius;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE(ContractionStep, warning_at_tick, starts_at_tick, safe_radius)

struct PhaseFourState {
    std::array<Coord, 4> safe_zone_center_tiles;
    std::uint8_t safe_radius;
    std::int16_t hazard_damage;
    std::optional<ContractionStep> next_contraction;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(PhaseFourState, safe_zone_center_tiles, safe_radius, hazard_damage, next_contraction)
inline void from_json(const Json& j, PhaseFourState& value) {
    j.at("safe_zone_center_tiles").get_to(value.safe_zone_center_tiles);
    j.at("safe_radius").get_to(value.safe_radius);
    j.at("hazard_damage").get_to(value.hazard_damage);
    get_optional_field(j, "next_contraction", value.next_contraction);
}

struct Observation {
    std::string match_id;
    std::uint16_t tick;
    TeamObservation team;
    std::vector<UnitObservation> visible_enemies;
    std::vector<TerrainObservation> terrain;
    std::vector<WellObservation> wells;
    std::vector<RelayObservation> relays;
    std::vector<WardenTelegraph> warden_telegraphs;
    std::optional<PhaseFourState> phase_four;
};
NLOHMANN_DEFINE_TYPE_NON_INTRUSIVE_ONLY_SERIALIZE(Observation, match_id, tick, team, visible_enemies, terrain, wells, relays, warden_telegraphs, phase_four)
inline void from_json(const Json& j, Observation& value) {
    j.at("match_id").get_to(value.match_id);
    j.at("tick").get_to(value.tick);
    j.at("team").get_to(value.team);
    j.at("visible_enemies").get_to(value.visible_enemies);
    j.at("terrain").get_to(value.terrain);
    j.at("wells").get_to(value.wells);
    j.at("relays").get_to(value.relays);
    j.at("warden_telegraphs").get_to(value.warden_telegraphs);
    get_optional_field(j, "phase_four", value.phase_four);
}

class AgentRng {
public:
    AgentRng(const std::string& match_id, std::uint8_t team_id)
        : match_id_(match_id), team_id_(team_id), state_(initial_state(match_id, team_id)) {
        if (match_id_.empty()) throw std::invalid_argument("invalid agent RNG match ID");
    }

    bool matches(const std::string& match_id, std::uint8_t team_id) const {
        return match_id_ == match_id && team_id_ == team_id;
    }

    std::uint64_t next_u64() {
        state_ += 0x9E3779B97F4A7C15ULL;
        std::uint64_t value = state_;
        value = (value ^ (value >> 30)) * 0xBF58476D1CE4E5B9ULL;
        value = (value ^ (value >> 27)) * 0x94D049BB133111EBULL;
        return value ^ (value >> 31);
    }

    std::uint64_t below(std::uint64_t upper_exclusive) {
        if (upper_exclusive == 0) {
            throw std::invalid_argument("upper_exclusive must be in [1, 2^64-1]");
        }
        const auto threshold = (std::uint64_t{0} - upper_exclusive) % upper_exclusive;
        auto value = next_u64();
        while (value < threshold) value = next_u64();
        return value % upper_exclusive;
    }

private:
    static std::uint64_t initial_state(const std::string& match_id, std::uint8_t team_id) {
        constexpr std::string_view domain = "deadlock-agent-rng-v1";
        std::uint64_t state = 0xCBF29CE484222325ULL;
        const auto absorb = [&state](std::uint8_t byte) {
            state = (state ^ byte) * 0x100000001B3ULL;
        };
        for (char raw_byte : domain) {
            absorb(static_cast<std::uint8_t>(static_cast<unsigned char>(raw_byte)));
        }
        absorb(0);
        for (char raw_byte : match_id) {
            absorb(static_cast<std::uint8_t>(static_cast<unsigned char>(raw_byte)));
        }
        absorb(0xFF);
        absorb(team_id);
        return state;
    }

    std::string match_id_;
    std::uint8_t team_id_;
    std::uint64_t state_;
};

inline std::optional<AgentRng>& process_agent_rng() {
    static std::optional<AgentRng> instance;
    return instance;
}

inline void initialize_agent_rng(const Observation& observation) {
    auto& instance = process_agent_rng();
    if (instance.has_value()) {
        if (!instance->matches(observation.match_id, observation.team.id)) {
            throw std::runtime_error("SDK process received a different match/team identity");
        }
        return;
    }
    instance.emplace(observation.match_id, observation.team.id);
}

inline AgentRng& agent_rng() {
    auto& instance = process_agent_rng();
    if (!instance.has_value()) {
        throw std::runtime_error("agent_rng() is available after the first scored observation");
    }
    return *instance;
}

inline void require_exact_keys(const Json& value, std::initializer_list<const char*> keys) {
    if (!value.is_object() || value.size() != keys.size()) {
        throw std::invalid_argument("invalid observation object shape");
    }
    for (const char* key : keys) {
        if (!value.contains(key)) throw std::invalid_argument("missing observation field");
    }
}

inline void require_array(const Json& value) {
    if (!value.is_array()) throw std::invalid_argument("invalid observation collection");
}

inline void require_integer_range(const Json& value, std::int64_t minimum,
                                  std::int64_t maximum) {
    if (!value.is_number_integer()) throw std::invalid_argument("invalid observation integer");
    if (value.is_number_unsigned()) {
        if (value.get<std::uint64_t>() > static_cast<std::uint64_t>(maximum)) {
            throw std::invalid_argument("observation integer is out of range");
        }
        return;
    }
    const auto number = value.get<std::int64_t>();
    if (number < minimum || number > maximum) {
        throw std::invalid_argument("observation integer is out of range");
    }
}

inline void require_optional_integer_range(const Json& value, std::int64_t minimum,
                                           std::int64_t maximum) {
    if (!value.is_null()) require_integer_range(value, minimum, maximum);
}

inline void require_boolean(const Json& value) {
    if (!value.is_boolean()) throw std::invalid_argument("invalid observation boolean");
}

inline void require_string(const Json& value) {
    if (!value.is_string()) throw std::invalid_argument("invalid observation string");
}

inline void validate_coord_shape(const Json& value) {
    require_exact_keys(value, {"x", "y"});
    require_integer_range(value.at("x"), 0, 255);
    require_integer_range(value.at("y"), 0, 255);
}

inline void validate_unit_shape(const Json& value) {
    require_exact_keys(value, {"id", "team_id", "kind", "x", "y", "hp", "immune"});
    require_integer_range(value.at("id"), 0, 65'535);
    require_optional_integer_range(value.at("team_id"), 0, 255);
    require_string(value.at("kind"));
    require_integer_range(value.at("x"), 0, 255);
    require_integer_range(value.at("y"), 0, 255);
    require_integer_range(value.at("hp"), -32'768, 32'767);
    require_boolean(value.at("immune"));
}

inline void validate_observation_shape(const Json& value) {
    require_exact_keys(value, {"match_id", "tick", "team", "visible_enemies", "terrain",
                               "wells", "relays", "warden_telegraphs", "phase_four"});
    require_string(value.at("match_id"));
    require_integer_range(value.at("tick"), 0, 65'535);

    const auto& team = value.at("team");
    require_exact_keys(team, {"id", "flux", "units"});
    require_integer_range(team.at("id"), 0, 255);
    require_integer_range(team.at("flux"), 0, 255);
    require_array(team.at("units"));
    for (const auto& unit : team.at("units")) validate_unit_shape(unit);

    require_array(value.at("visible_enemies"));
    for (const auto& unit : value.at("visible_enemies")) validate_unit_shape(unit);

    require_array(value.at("terrain"));
    for (const auto& cell : value.at("terrain")) {
        require_exact_keys(cell, {"x", "y", "kind", "object_id"});
        require_integer_range(cell.at("x"), 0, 255);
        require_integer_range(cell.at("y"), 0, 255);
        require_string(cell.at("kind"));
        require_optional_integer_range(cell.at("object_id"), 0, 255);
    }

    require_array(value.at("wells"));
    for (const auto& well : value.at("wells")) {
        require_exact_keys(well, {"id", "position", "charged", "available_from_tick"});
        require_integer_range(well.at("id"), 0, 255);
        validate_coord_shape(well.at("position"));
        require_boolean(well.at("charged"));
        require_optional_integer_range(well.at("available_from_tick"), 0, 65'535);
    }

    require_array(value.at("relays"));
    for (const auto& relay : value.at("relays")) {
        require_exact_keys(relay, {"id", "x", "y", "owner_team_id", "contested", "corrupted",
                                   "uncontested_owner_ticks"});
        require_integer_range(relay.at("id"), 0, 255);
        require_integer_range(relay.at("x"), 0, 255);
        require_integer_range(relay.at("y"), 0, 255);
        require_optional_integer_range(relay.at("owner_team_id"), 0, 255);
        require_boolean(relay.at("contested"));
        require_boolean(relay.at("corrupted"));
        require_integer_range(relay.at("uncontested_owner_ticks"), 0, 255);
    }

    require_array(value.at("warden_telegraphs"));
    for (const auto& event : value.at("warden_telegraphs")) {
        require_exact_keys(event, {"kind", "starts_at_tick", "ends_after_tick", "center", "relay_id",
                                   "tiles"});
        require_string(event.at("kind"));
        require_integer_range(event.at("starts_at_tick"), 0, 65'535);
        require_integer_range(event.at("ends_after_tick"), 0, 65'535);
        if (!event.at("center").is_null()) validate_coord_shape(event.at("center"));
        require_optional_integer_range(event.at("relay_id"), 0, 255);
        require_array(event.at("tiles"));
        for (const auto& tile : event.at("tiles")) validate_coord_shape(tile);
    }

    const auto& phase_four = value.at("phase_four");
    if (!phase_four.is_null()) {
        require_exact_keys(phase_four, {"safe_zone_center_tiles", "safe_radius", "hazard_damage",
                                        "next_contraction"});
        require_array(phase_four.at("safe_zone_center_tiles"));
        if (phase_four.at("safe_zone_center_tiles").size() != 4) {
            throw std::invalid_argument("invalid safe-zone center count");
        }
        for (const auto& center : phase_four.at("safe_zone_center_tiles")) {
            validate_coord_shape(center);
        }
        require_integer_range(phase_four.at("safe_radius"), 0, 255);
        require_integer_range(phase_four.at("hazard_damage"), -32'768, 32'767);
        const auto& next = phase_four.at("next_contraction");
        if (!next.is_null()) {
            require_exact_keys(next, {"warning_at_tick", "starts_at_tick", "safe_radius"});
            require_integer_range(next.at("warning_at_tick"), 0, 65'535);
            require_integer_range(next.at("starts_at_tick"), 0, 65'535);
            require_integer_range(next.at("safe_radius"), 0, 255);
        }
    }
}

enum class Direction { North, East, South, West };

inline const char* direction_name(Direction direction) {
    switch (direction) {
        case Direction::North: return "N";
        case Direction::East: return "E";
        case Direction::South: return "S";
        case Direction::West: return "W";
    }
    throw std::invalid_argument("invalid movement direction");
}

struct MoveAction {
    std::uint16_t unit_id;
    Direction direction;
    std::uint8_t steps;
};

struct AttackAction {
    std::uint16_t unit_id;
    std::uint16_t target_unit_id;
};

struct DefendAction { std::uint16_t unit_id; };
struct HarvestAction { std::uint16_t unit_id; };

struct CaptureAction {
    std::uint16_t unit_id;
    std::uint8_t relay_id;
};

struct ScanAction { std::uint16_t unit_id; };
struct WaitAction { std::uint16_t unit_id; };

using UnitAction = std::variant<MoveAction, AttackAction, DefendAction, HarvestAction,
                                CaptureAction, ScanAction, WaitAction>;

struct ActionBundle {
    std::vector<UnitAction> actions;
    std::vector<std::uint16_t> priority;
};

inline Json action_to_json(const UnitAction& action) {
    return std::visit([](const auto& value) -> Json {
        using T = std::decay_t<decltype(value)>;
        if constexpr (std::is_same_v<T, MoveAction>) {
            if (value.steps < 1 || value.steps > 2) {
                throw std::invalid_argument("invalid movement steps");
            }
            return Json{{"unit_id", value.unit_id}, {"action", "MOVE"},
                        {"direction", direction_name(value.direction)}, {"steps", value.steps}};
        } else if constexpr (std::is_same_v<T, AttackAction>) {
            return Json{{"unit_id", value.unit_id}, {"action", "ATTACK"},
                        {"target_unit_id", value.target_unit_id}};
        } else if constexpr (std::is_same_v<T, CaptureAction>) {
            return Json{{"unit_id", value.unit_id}, {"action", "CAPTURE"},
                        {"relay_id", value.relay_id}};
        } else if constexpr (std::is_same_v<T, DefendAction>) {
            return Json{{"unit_id", value.unit_id}, {"action", "DEFEND"}};
        } else if constexpr (std::is_same_v<T, HarvestAction>) {
            return Json{{"unit_id", value.unit_id}, {"action", "HARVEST"}};
        } else if constexpr (std::is_same_v<T, ScanAction>) {
            return Json{{"unit_id", value.unit_id}, {"action", "SCAN"}};
        } else {
            return Json{{"unit_id", value.unit_id}, {"action", "WAIT"}};
        }
    }, action);
}

inline int protocol_writer_fd() {
    const char* configured_fd = std::getenv(kProtocolFdEnv);
    if (configured_fd == nullptr) return ::dup(STDOUT_FILENO);

    char* end = nullptr;
    errno = 0;
    const long parsed_fd = std::strtol(configured_fd, &end, 10);
    if (errno != 0 || end == configured_fd || *end != '\0' || parsed_fd < 3 ||
        parsed_fd > INT_MAX) {
        return -1;
    }
    const int fd = static_cast<int>(parsed_fd);
    return ::fcntl(fd, F_GETFD) == -1 ? -1 : fd;
}

inline bool write_protocol(int fd, const Json& value) {
    const std::string encoded = value.dump() + "\n";
    if (encoded.size() > kMaxResponseBytes) return false;
    std::size_t offset = 0;
    while (offset < encoded.size()) {
        const auto written = ::write(fd, encoded.data() + offset, encoded.size() - offset);
        if (written < 0 && errno == EINTR) continue;
        if (written <= 0) return false;
        offset += static_cast<std::size_t>(written);
    }
    return true;
}

inline bool read_bounded_line(std::istream& input, std::string& line, bool& oversized) {
    line.clear();
    oversized = false;
    bool received_bytes = false;
    char byte = 0;
    while (input.get(byte)) {
        received_bytes = true;
        if (byte == '\n') {
            if (line.size() >= kMaxLineBytes) oversized = true;
            return true;
        }
        if (line.size() < kMaxLineBytes) {
            line.push_back(byte);
        } else {
            oversized = true;
        }
    }
    return received_bytes;
}

inline int run(const std::function<ActionBundle(const Observation&)>& decision_fn) {
    const int protocol_fd = protocol_writer_fd();
    if (protocol_fd < 0 || ::dup2(STDERR_FILENO, STDOUT_FILENO) < 0) return 70;
    std::string line;
    bool oversized = false;
    while (read_bounded_line(std::cin, line, oversized)) {
        if (oversized) {
            std::cerr << "observation exceeds protocol size limit\n";
            continue;
        }
        try {
            const Json request = Json::parse(line);
            const auto match_id = request.at("match_id");
            const auto& tick_wire = request.at("tick");
            require_integer_range(tick_wire, 0, 65'535);
            const auto tick = tick_wire.get<int>();
            if (!match_id.is_string()) throw std::runtime_error("invalid match_id/tick");
            if (tick == 0) {
                if (!write_protocol(protocol_fd, Json{{"match_id", match_id}, {"tick", 0}, {"status", "READY"}, {"actions", Json::array()}, {"priority", Json::array()}})) return 70;
                continue;
            }
            const Json& observation_wire = request.at("observation");
            validate_observation_shape(observation_wire);
            const Observation state = observation_wire.get<Observation>();
            if (state.match_id != match_id.get<std::string>() || state.tick != tick) {
                throw std::runtime_error("outer and observation identity or tick differ");
            }
            initialize_agent_rng(state);
            const ActionBundle decision = decision_fn(state);
            if (decision.actions.size() > 2 || decision.priority.size() > 2) return 70;
            Json response{
                {"match_id", match_id}, {"tick", tick},
                {"actions", Json::array()}, {"priority", decision.priority},
            };
            for (const auto& action : decision.actions) {
                response["actions"].push_back(action_to_json(action));
            }
            if (!write_protocol(protocol_fd, response)) return 70;
        } catch (const std::exception& error) {
            std::cerr << "agent protocol error: " << error.what() << '\n';
        }
    }
    ::close(protocol_fd);
    return 0;
}
}  // namespace deadlock
