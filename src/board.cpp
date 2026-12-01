#include "board.h"

#include <stdexcept>

#include <algorithm>

#include <vector>

#include <deque>
#include <iostream>

#include <set>


namespace Santorini {

  // ############################################################################

  // # Constructor and Parser

  // ############################################################################

  Board::Board(const std::string & position) {

    _parse_position(position);

    _hash = _calculate_full_hash();

  }

  void Board::_parse_position(const std::string & position) {

    if (position.length() != 54) {

      throw std::invalid_argument("Invalid position: Expected length 54, got " + std::to_string(position.length()));

    }

    int num_gray_workers = 0;

    int num_blue_workers = 0;

    for (int i = 0; i < 25; ++i) {

      int height = position[2 * i] - '0';

      if (height < 0 || height > 4) throw std::invalid_argument("Invalid block height");

      _blocks[i] = height;

      char worker_code = position[2 * i + 1];

      if (worker_code == 'G') {

        if (num_gray_workers >= 2) throw std::invalid_argument("More than 2 gray workers");

        _workers[num_gray_workers++] = i;

      } else if (worker_code == 'B') {

        if (num_blue_workers >= 2) throw std::invalid_argument("More than 2 blue workers");

        _workers[2 + num_blue_workers++] = i;

      } else if (worker_code != 'N') {

        throw std::invalid_argument("Invalid worker code");

      }

    }

    if (num_gray_workers != 2 || num_blue_workers != 2) {

      throw std::invalid_argument("Invalid worker count");

    }

    if (position[50] == '0') _turn = 1;

    else if (position[50] == '1') _turn = -1;

    else throw std::invalid_argument("Invalid turn character");

    int god1_val = Constants::god_from_char(position[51]);

    int god2_val = Constants::god_from_char(position[52]);

    if (god1_val < 0 || god2_val < 0) {

      throw std::invalid_argument("Invalid god ID");

    }

    _gods[0] = static_cast < Constants::God > (god1_val);

    _gods[1] = static_cast < Constants::God > (god2_val);

    _prevent_up_next_turn = (position[53] == '1');

    _workers_map.fill(-1);
    for (int i=0; i < 4; i++) {
      _workers_map[_workers[i]] = i;
    }

  }

  std::string Board::to_text() const {

    std::string pos_str;

    pos_str.reserve(54);

    std::array < char, 25 > worker_map {};

    worker_map.fill('N');

    worker_map[_workers[0]] = 'G';

    worker_map[_workers[1]] = 'G';

    worker_map[_workers[2]] = 'B';

    worker_map[_workers[3]] = 'B';

    for (int i = 0; i < 25; ++i) {

      pos_str += std::to_string(_blocks[i]);

      pos_str += worker_map[i];

    }

    pos_str += (_turn == 1 ? '0' : '1');

    pos_str += Constants::god_to_char(_gods[0]);

    pos_str += Constants::god_to_char(_gods[1]);

    pos_str += (_prevent_up_next_turn ? '1' : '0');

    return pos_str;

  }

  bool Board::_sanity_check_workers() const {
    for (int i=0; i < 4; i++) {
      if (_workers_map[_workers[i]] != i) return false;
    }
    auto counter = 0;
    for (int i=0; i < 25; i++) {
      counter += _workers_map[i];
    }
    if (counter != -15) return false;
    return true;
  }

  // ############################################################################

  // # Public Methods

  // ############################################################################

  void Board::make_move(const Moves::Move & move) {

    _last_move_height_diff = 0;

    // Artemis can also win from h3 by stepping down to h2 and up onto another h3.
    _won = (_blocks[move.from_sq] < 3 && _blocks[move.to_sq] == 3) ||
           (move.god == Constants::God::ARTEMIS && _artemis_climb_back_step(move.from_sq, move.to_sq));

    _execute_god_move(move);

    int current_player_idx = (_turn == 1) ? 0 : 1;

    if (_gods[current_player_idx] == Constants::God::ATHENA && _last_move_height_diff > 0) {

      if (!_prevent_up_next_turn) _xor_hash(Constants::ATHENA_EFFECT);

      _prevent_up_next_turn = true;

    } else {

      if (_prevent_up_next_turn) _xor_hash(Constants::ATHENA_EFFECT);

      _prevent_up_next_turn = false;

    }

    _turn *= -1;

    _xor_hash(Constants::ZOBRIST_TURN);

    if (Constants::DEBUG) {
      if (!_sanity_check_workers() || _workers_map[move.to_sq] == -1) {
        std::cout << to_text() << std::endl;
        std::abort();
      }
    }

  }

  void Board::unmake_move(const Moves::Move & move) {
    if (Constants::DEBUG) {
      if (!_sanity_check_workers()) {
        std::cout << to_text() << std::endl;
        std::abort();
      }
    }

    _turn *= -1;
    _xor_hash(Constants::ZOBRIST_TURN);

    if (_prevent_up_next_turn != move.had_athena_flag) {
      _xor_hash(Constants::ATHENA_EFFECT);
    }

    _prevent_up_next_turn = move.had_athena_flag;
    _won = false;

    _undo_god_move(move);

  }

  void Board::make_null_move() {

    _xor_hash(Constants::ZOBRIST_TURN);

    _turn *= -1;

    if (_prevent_up_next_turn) {

      _xor_hash(Constants::ATHENA_EFFECT);

      _prevent_up_next_turn = false;

    }

  }

  void Board::unmake_null_move(bool prev_prevent_up_flag) {

    _xor_hash(Constants::ZOBRIST_TURN);

    _turn *= -1;

    if (prev_prevent_up_flag) {

      _xor_hash(Constants::ATHENA_EFFECT);

      _prevent_up_next_turn = true;

    }

  }

  std::vector<Moves::Move>Board::generate_moves() const {
    auto moves = _generate_god_moves();

    for (auto & move: moves) {
      move.had_athena_flag = _prevent_up_next_turn;
    }
    return moves;
  }

  std::vector<Moves::Move>Board::generate_climber_moves() const {
    auto moves = _generate_climber_god_moves();

    for (auto & move: moves) {
      move.had_athena_flag = _prevent_up_next_turn;
    }
    return moves;
  }

  std::vector<Moves::Move>Board::generate_quiet_moves() const {
    auto moves = _generate_quiet_god_moves();

    for (auto & move: moves) {
      move.had_athena_flag = _prevent_up_next_turn;
    }
    return moves;
  }

  int Board::check_state() {
    int last_player = -_turn;
    if (_won) return last_player;
    int last_player_idx = (last_player == 1) ? 0 : 1;

    if (_last_move_height_diff <= -2 && _gods[last_player_idx] == Constants::God::PAN) {
      return last_player;
    }

    if (!player_has_any_valid_move()) {
      return -_turn;
    }

    return 0;
  }

  // ############################################################################

  // # Hashing

  // ############################################################################

  uint64_t Board::_calculate_full_hash() const {

    uint64_t h = 0;

    for (sq_i i = 0; i < 25; ++i) {

      if (_blocks[i] > 0) {

        h ^= Constants::ZOBRIST_BLOCKS[i][_blocks[i] - 1];

      }

    }

    for (int i = 0; i < 4; ++i) {

      h ^= Constants::ZOBRIST_WORKERS[_workers[i]][_player_of_worker(i)];

    }

    if (_turn == -1) {

      h ^= Constants::ZOBRIST_TURN;

    }

    if (_prevent_up_next_turn) {

      h ^= Constants::ATHENA_EFFECT;

    }

    return h;

  }

  // ############################################################################

  // # Helper Methods

  // ############################################################################

  int Board::_player_of_worker(int worker_index) const {
    return (worker_index < 2) ? 0 : 1;
  }

  bool Board::_is_opponent_worker(int worker_index) const {
    return (_turn == 1) ? (worker_index >= 2) : (worker_index < 2);
  }

  bool Board::_is_ally_worker(int worker_index) const {
    return !_is_opponent_worker(worker_index);
  }

  std::optional < int > Board::_which_worker_is_here(sq_i s) const {
    auto oc = _workers_map[s];
    if (oc == -1) {
      return std::nullopt;
    }
      return oc; // Implicit conversion to std::optional<int> works here
    }



  void Board::_move_worker(sq_i from, sq_i to) {
    auto idx = _workers_map[from];

    _xor_hash(Constants::ZOBRIST_WORKERS[from][_player_of_worker(idx)]);
    _xor_hash(Constants::ZOBRIST_WORKERS[to][_player_of_worker(idx)]);

    _workers[idx] = to;
    if (from == to) return;
    _workers_map[to] = idx;
    _workers_map[from] = -1;

  }

  void Board::_swap_workers(sq_i sq1, sq_i sq2) {
    // 1. Get the indices of the workers at each square.
    int w1_idx = *_which_worker_is_here(sq1);
    int w2_idx = *_which_worker_is_here(sq2);

    // 2. Update the Zobrist hash by XORing out old positions and XORing in new ones.
    _xor_hash(Constants::ZOBRIST_WORKERS[sq1][_player_of_worker(w1_idx)]); // Remove w1 from sq1
    _xor_hash(Constants::ZOBRIST_WORKERS[sq2][_player_of_worker(w2_idx)]); // Remove w2 from sq2
    _xor_hash(Constants::ZOBRIST_WORKERS[sq2][_player_of_worker(w1_idx)]); // Add w1 to sq2
    _xor_hash(Constants::ZOBRIST_WORKERS[sq1][_player_of_worker(w2_idx)]); // Add w2 to sq1

    // 3. Update the source-of-truth _workers array.
    _workers[w1_idx] = sq2;
    _workers[w2_idx] = sq1;

    // 4. Update the _workers_map lookup table.
    _workers_map[sq1] = w2_idx;
    _workers_map[sq2] = w1_idx;
  }

  void Board::_move_worker_back(int worker_idx, sq_i original_pos) {

    sq_i current_pos = _workers[worker_idx];

    _xor_hash(Constants::ZOBRIST_WORKERS[current_pos][_player_of_worker(worker_idx)]);

    _xor_hash(Constants::ZOBRIST_WORKERS[original_pos][_player_of_worker(worker_idx)]);

    _workers[worker_idx] = original_pos;
    if (current_pos == original_pos) return;
    _workers_map[current_pos] = -1;
    _workers_map[original_pos] = worker_idx;

  }

  void Board::_inc_block(sq_i s) {

    int8_t h = _blocks[s];

    if (h > 0) _xor_hash(Constants::ZOBRIST_BLOCKS[s][h - 1]);

    _blocks[s]++;

    _xor_hash(Constants::ZOBRIST_BLOCKS[s][h]);

  }

  void Board::_dec_block(sq_i s) {

    int8_t h = _blocks[s];

    _xor_hash(Constants::ZOBRIST_BLOCKS[s][h - 1]);

    _blocks[s]--;

    if (_blocks[s] > 0) _xor_hash(Constants::ZOBRIST_BLOCKS[s][_blocks[s] - 1]);

  }

  void Board::_restore_block_height(sq_i s, int8_t original_height) {

    int8_t current_h = _blocks[s];

    if (current_h > 0) _xor_hash(Constants::ZOBRIST_BLOCKS[s][current_h - 1]);

    _blocks[s] = original_height;

    if (original_height > 0) _xor_hash(Constants::ZOBRIST_BLOCKS[s][original_height - 1]);

  }



  std::optional < sq_i > Board::_calculate_push_square(sq_i from_sq, sq_i to_sq) const{

    // Calculate the direction vector (dx, dy)

    int dx = (to_sq % 5) - (from_sq % 5);

    int dy = (to_sq / 5) - (from_sq / 5);

    // Calculate the new coordinates for the pushed worker

    int push_r = (to_sq / 5) + dy;

    int push_c = (to_sq % 5) + dx;

    // Check if the new square is within the 5x5 board boundaries

    if (push_r >= 0 && push_r <= 4 && push_c >= 0 && push_c <= 4) {

      // If it is, return the new square index

      return static_cast < sq_i > (push_r * 5 + push_c);

    }

    // If the pushed square is off the board, return null

    return std::nullopt;

  }

  bool Board::_height_ok(sq_i from, sq_i to) const {
    return _blocks[to] - _blocks[from] <= 1;
  }

  bool Board::_move_checks(sq_i from, sq_i to) const {
    return _height_ok(from, to) && adj_ok(from, to) && is_free(to);
  }

  bool Board::_build_ok(sq_i from, sq_i to, sq_i build) const {

    if (!adj_ok(to, build) || to == build) return false;

    return (from == build) || is_free(build);

  }

  bool Board::_complete_checks(sq_i from, sq_i to, sq_i build) const {
    return _move_checks(from, to) && _build_ok(from, to, build);
  }

  bool Board::player_has_any_valid_move() {

    int current_player_idx = (_turn == 1) ? 0 : 1;

    Constants::God god = _gods[current_player_idx];

    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {

      sq_i w_pos = _workers[start_idx + i];

      for (sq_i to_sq: Constants::NEIGHBOURS[w_pos]) {
        // Cannot move to a domed square
        if (_blocks[to_sq] == 4) continue;
        int from_h = _blocks[w_pos];
        int to_h = _blocks[to_sq];
        if (god == Constants::God::OLD_HERMES || god == Constants::God::HERMES) {
          // Hermes can always stay put and build on a free neighbour.
          if (is_free(to_sq)) {
            return true;
          }
          continue; // Skip build checks for Hermes' initial move
        }
        // Cannot move up more than one level
        if (to_h - from_h > 1) continue;
        // Athena's power prevents moving up
        if (_prevent_up_next_turn && to_h > from_h) continue;
        auto occupant = _which_worker_is_here(to_sq);
        if (!occupant) { // Standard move to an empty square
          // A valid move requires a subsequent valid build
          for (sq_i build_sq: Constants::NEIGHBOURS[to_sq]) {
            if (_blocks[build_sq] < 4 && (is_free(build_sq) || build_sq == w_pos)) {
              return true;
            }
          }
        } else { // Square is occupied
          if (_is_opponent_worker( * occupant)) {
            if (god == Constants::God::OLD_APOLLO || (god == Constants::God::APOLLO && to_h <= from_h)) {
              // Apollo swap: the current worker moves to `to_sq`, the opponent worker moves to `w_pos`.
              // A valid Apollo move requires a subsequent valid build from the new position (`to_sq`).
              for (sq_i build_sq: Constants::NEIGHBOURS[to_sq]) {
                // Apollo cannot build on the square the opponent worker moves to (`w_pos`),
                // nor on a domed square, nor on an occupied square (after the swap).
                if (build_sq != w_pos && _blocks[build_sq] < 4 && is_free(build_sq)) {
                  return true;
                }
              }
            } else if (god == Constants::God::MINOTAUR) {
              // Minotaur push: opponent worker is pushed to `push_sq`.
              auto push_sq_opt = _calculate_push_square(w_pos, to_sq);
              // Check if the push is valid (within board and target square is free)
              if (push_sq_opt.has_value() && is_free( * push_sq_opt)) {
                sq_i push_sq = * push_sq_opt; // Get the actual square value
                // A valid Minotaur move requires a subsequent valid build.
                // The Minotaur worker moves to `to_sq`.
                for (sq_i build_sq: Constants::NEIGHBOURS[to_sq]) {
                  // Cannot build on the square just moved from (`w_pos`),
                  // nor the square the pushed worker landed on (`push_sq`),
                  // nor a domed square, nor an occupied square.
                  if (build_sq != w_pos && build_sq != push_sq && _blocks[build_sq] < 4 && is_free(build_sq)) {
                    return true;
                  }
                }
              }
            }
          }
        }
      }
    }
    return false;
  }

  // ############################################################################

  // # God Dispatchers

  // ############################################################################

  /**
 * @brief Executes a move on the board using the unified Move object.
 *
 * This method interprets the properties of the given Move object to perform
 * the correct actions based on the specified god's power. It assumes the
 * existence of helper methods like _move_worker, _swap_workers, _build_at,
 * and board state variables like _workers, _heights, and _athena_flag.
 */
void Board::_execute_god_move(const Moves::Move& move) {
  switch (move.god) {
    case Constants::God::HERMES: {
      _last_move_height_diff = _blocks[move.to_sq] - _blocks[move.from_sq];
      if (move.from2 >= 0) {
        _relocate_pair(move.from_sq, move.to_sq, move.from2, move.to2);
      } else {
        _move_worker(move.from_sq, move.to_sq);
      }
      _inc_block(move.build_sq);
      break;
    }

    case Constants::God::APOLLO:
    case Constants::God::OLD_APOLLO: {
      auto opponent_idx_opt = _which_worker_is_here(move.to_sq);

      if (opponent_idx_opt.has_value()) {
        _swap_workers(move.from_sq, move.to_sq);
      } else {
        _move_worker(move.from_sq, move.to_sq);
      }

      _inc_block(move.build_sq);
      break;
    }

    case Constants::God::MINOTAUR: {
      auto occupant_idx = _which_worker_is_here(move.to_sq);
      if (occupant_idx) {
        int dx = (move.to_sq % 5) - (move.from_sq % 5);
        int dy = (move.to_sq / 5) - (move.from_sq / 5);

        sq_i push_sq = (move.to_sq / 5 + dy) * 5 + ((move.to_sq % 5) + dx);
        _move_worker_back(*occupant_idx, push_sq);
      }

      _move_worker(move.from_sq, move.to_sq);
      _inc_block(move.build_sq);
      break;
    }

    case Constants::God::PROMETHEUS: {
      // Perform the optional pre-move build if it exists.
      if (move.extra_build_sq.has_value()) {
        _inc_block(*move.extra_build_sq);
      }
      if (_blocks[move.build_sq]>=4) {
        std::cout << "here " << move.build_sq << "\n";
      }
      _move_worker(move.from_sq, move.to_sq);
      _inc_block(move.build_sq);
      break;
    }

    case Constants::God::DEMETER:
    case Constants::God::HEPHAESTUS: {
      _move_worker(move.from_sq, move.to_sq);
      _inc_block(move.build_sq);
      // Perform the second build if it exists.
      if (move.extra_build_sq.has_value()) {
        _inc_block(*move.extra_build_sq);
      }
      break;
    }
    // Atlas can build a dome at any level.
    case Constants::God::ATLAS: {
      _move_worker(move.from_sq, move.to_sq);
      if (move.dome) {
        _restore_block_height(move.build_sq, 4);
      } else {
        _inc_block(move.build_sq);
      }
      break;
    }

    // Athena sets a flag if she moves up.
    case Constants::God::ATHENA: {
      _last_move_height_diff = _blocks[move.to_sq] - _blocks[move.from_sq];
      _move_worker(move.from_sq, move.to_sq);
      _inc_block(move.build_sq);
      break;
    }

    // Default case for gods with standard move-then-build mechanics.
    // This includes Artemis, Hermes, and Pan, as their special powers relate
    // to move *generation* or win *conditions*, not the execution of a single move.
    case Constants::God::ARTEMIS:
    case Constants::God::OLD_HERMES:
    case Constants::God::PAN: {
      default:
        _last_move_height_diff = _blocks[move.to_sq] - _blocks[move.from_sq];
        _move_worker(move.from_sq, move.to_sq);
        _inc_block(move.build_sq);
      break;
    }
  }
}
void Board::_undo_god_move(const Moves::Move& move) {
  // Restore the Athena flag to its state *before* the move was made.
  // This value should be stored in the Move object.
  _prevent_up_next_turn = move.had_athena_flag;

  switch (move.god) {
    case Constants::God::HERMES: {
      _dec_block(move.build_sq);
      if (move.from2 >= 0) {
        _relocate_pair(move.to_sq, move.from_sq, move.to2, move.from2);
      } else {
        _move_worker_back(*_which_worker_is_here(move.to_sq), move.from_sq);
      }
      _last_move_height_diff = 0;
      break;
    }

    case Constants::God::APOLLO:
    case Constants::God::OLD_APOLLO: {
      _dec_block(move.build_sq);

      auto opponent_idx_opt = _which_worker_is_here(move.from_sq);

      if (opponent_idx_opt.has_value() && _is_opponent_worker(*opponent_idx_opt)) {
        _swap_workers(move.from_sq, move.to_sq);
      } else {
        int my_worker_idx = *_which_worker_is_here(move.to_sq);
        _move_worker_back(my_worker_idx, move.from_sq);
      }
      break;
    }

    case Constants::God::MINOTAUR: {
      _dec_block(move.build_sq);
      int my_worker_idx = *_which_worker_is_here(move.to_sq);
      _move_worker_back(my_worker_idx, move.from_sq);

      if (move.minotaur_pushed) {
        int dx = (move.to_sq % 5) - (move.from_sq % 5);
        int dy = (move.to_sq / 5) - (move.from_sq / 5);
        sq_i push_sq = ((move.to_sq / 5) + dy) * 5 + ((move.to_sq % 5) + dx);
        int opp_idx = *_which_worker_is_here(push_sq);
        _move_worker_back(opp_idx, move.to_sq);
      }
      break;
    }

    case Constants::God::DEMETER:
    case Constants::God::HEPHAESTUS:
    case Constants::God::PROMETHEUS: {
      _dec_block(move.build_sq);
      int worker_idx = *_which_worker_is_here(move.to_sq);
      _move_worker_back(worker_idx, move.from_sq);
      if (move.extra_build_sq) _dec_block(*move.extra_build_sq);
      break;
    }

    case Constants::God::ATLAS: {
      _restore_block_height(move.build_sq, *move.original_height);
      int worker_idx = *_which_worker_is_here(move.to_sq);
      _move_worker_back(worker_idx, move.from_sq);
      break;
    }

    case Constants::God::ATHENA: {
      _dec_block(move.build_sq);
      int worker_idx = *_which_worker_is_here(move.to_sq);
      _move_worker_back(worker_idx, move.from_sq);
      _last_move_height_diff = 0;
      break;
    }

    case Constants::God::ARTEMIS:
    case Constants::God::OLD_HERMES:
    case Constants::God::PAN:
    default: {
      _dec_block(move.build_sq);
      int worker_idx = *_which_worker_is_here(move.to_sq);
      _move_worker_back(worker_idx, move.from_sq);
      _last_move_height_diff = 0;
      break;
    }
  }
}

bool Board::_blocked_by_athena(const int from_sq, const int to_sq) const {

  return _prevent_up_next_turn && _blocks[to_sq] > _blocks[from_sq];

}

  std::vector<Moves::Move> Board::_generate_god_moves() const {
    auto moves = _generate_climber_god_moves();
    auto quiet_moves = _generate_quiet_god_moves();
    moves.insert(moves.end(), quiet_moves.begin(), quiet_moves.end());
    return moves;
  }

  std::vector<Moves::Move>Board::_generate_climber_god_moves() const {

    int current_player_idx = (_turn == 1) ? 0 : 1;

    switch (_gods[current_player_idx]) {
      case Constants::God::OLD_APOLLO:
        return _generate_climber_apollo_moves(true);
      case Constants::God::APOLLO:
        return _generate_climber_apollo_moves(false);
      case Constants::God::HERMES:
        return _generate_climber_hermes_power_moves();
      case Constants::God::ARTEMIS:
        return _generate_climber_artemis_moves();
      case Constants::God::ATHENA:
        return _generate_climber_athena_moves();
      case Constants::God::ATLAS:
        return _generate_climber_atlas_moves();
      case Constants::God::DEMETER:
        return _generate_climber_demeter_moves();
      case Constants::God::HEPHAESTUS:
        return _generate_climber_hephaestus_moves();
      case Constants::God::OLD_HERMES:
        return _generate_climber_hermes_moves();
      case Constants::God::MINOTAUR:
        return _generate_climber_minotaur_moves();
      case Constants::God::PAN:
        return _generate_climber_pan_moves();
      case Constants::God::PROMETHEUS:
        return _generate_climber_prometheus_moves();
    }
    return {};
  }

  std::vector<Moves::Move>Board::_generate_quiet_god_moves() const {

    int current_player_idx = (_turn == 1) ? 0 : 1;

    switch (_gods[current_player_idx]) {
      case Constants::God::OLD_APOLLO:
      case Constants::God::APOLLO:
        return _generate_quiet_apollo_moves();
      case Constants::God::HERMES:
        return _generate_quiet_hermes_power_moves();
      case Constants::God::ARTEMIS:
        return _generate_quiet_artemis_moves();
      case Constants::God::ATHENA:
        return _generate_quiet_athena_moves();
      case Constants::God::ATLAS:
        return _generate_quiet_atlas_moves();
      case Constants::God::DEMETER:
        return _generate_quiet_demeter_moves();
      case Constants::God::HEPHAESTUS:
        return _generate_quiet_hephaestus_moves();
      case Constants::God::OLD_HERMES:
        return _generate_quiet_hermes_moves();
      case Constants::God::MINOTAUR:
        return _generate_quiet_minotaur_moves();
      case Constants::God::PAN:
        return _generate_quiet_pan_moves();
      case Constants::God::PROMETHEUS:
        return _generate_quiet_prometheus_moves();
    }
    return {};
  }

// --- Apollo ---
std::vector<Moves::Move> Board::_generate_climber_apollo_moves(bool swap_up) const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (_blocks[to_sq] - _blocks[from_sq] > 1) continue;

      auto occupant = _which_worker_is_here(to_sq);
      if (_blocks[to_sq] == 4 || (occupant && _is_ally_worker(*occupant))) continue;
      if (occupant && !swap_up) continue; // Apollo only swaps level or down

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (build_sq == to_sq) continue;
        if (build_sq == from_sq) {
          if (occupant || _blocks[build_sq] == 4) continue;
        } else if (!is_free(build_sq)) continue;
        const auto win = _blocks[to_sq] == 3;
        auto mv = Moves::Move(from_sq, to_sq, build_sq, get_current_god());
        mv.winning = win;
        moves.emplace_back(mv);
      }
    }
  }
  return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_apollo_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
      if (_blocked_by_athena(from_sq, to_sq)) continue;

      auto occupant = _which_worker_is_here(to_sq);
      if (_blocks[to_sq] == 4 || (occupant && _is_ally_worker(*occupant))) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (build_sq == to_sq) continue;
        if (build_sq == from_sq) {
          if (occupant || _blocks[build_sq] == 4) continue;
        } else if (!is_free(build_sq)) continue;
        moves.emplace_back(from_sq, to_sq, build_sq, get_current_god());
      }
    }
  }
  return moves;
}

// --- Artemis ---
std::vector<Moves::Move> Board::_generate_climber_artemis_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (!_move_checks(from_sq, to_sq)) continue;

      // First move is a climber
      if (_blocks[to_sq] > _blocks[from_sq]) {

        for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
          if (_build_ok(from_sq, to_sq, build_sq)) {
            const auto win = _blocks[to_sq] == 3;
            auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ARTEMIS);
            mv.winning = win;
            moves.emplace_back(mv);
          }
        }
      }

      for (sq_i second_sq : Constants::NEIGHBOURS[to_sq]) {
        if (second_sq == from_sq || !_move_checks(to_sq, second_sq) || _blocked_by_athena(to_sq, second_sq)) continue;

        // Second move is a climber (relative to start)
        if (_blocks[second_sq] > _blocks[from_sq]) {
            for (sq_i build_sq : Constants::NEIGHBOURS[second_sq]) {
                if (_build_ok(from_sq, second_sq, build_sq)) {
                  const auto win = _blocks[second_sq] == 3;
                  auto mv = Moves::Move(from_sq, second_sq, build_sq, Constants::God::ARTEMIS);
                  mv.winning = win;
                  moves.emplace_back(mv);
                }
            }
        }
      }
    }

    // From h3, stepping down to h2 and back up onto another h3 also wins.
    if (_blocks[from_sq] == 3) {
      for (sq_i to_sq = 0; to_sq < 25; ++to_sq) {
        if (!_artemis_climb_back_step(from_sq, to_sq)) continue;
        for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
          if (_build_ok(from_sq, to_sq, build_sq)) {
            auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ARTEMIS);
            mv.winning = true;
            moves.emplace_back(mv);
          }
        }
      }
    }
  }
  return moves;
}

std::optional<sq_i> Board::_artemis_climb_back_step(sq_i from, sq_i to) const {
  if (from == to || _blocks[from] != 3 || _blocks[to] != 3 || !is_free(to)) return std::nullopt;
  for (sq_i mid : Constants::NEIGHBOURS[from]) {
    if (_blocks[mid] == 2 && adj_ok(mid, to) && is_free(mid) && !_blocked_by_athena(mid, to)) {
      return mid;
    }
  }
  return std::nullopt;
}

std::vector<Moves::Move> Board::_generate_quiet_artemis_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (!_move_checks(from_sq, to_sq)) continue;

      // First move is quiet. Reaching an h3 from h3 is a climber when a step down and up exists.
      if (_blocks[to_sq] <= _blocks[from_sq] && !_artemis_climb_back_step(from_sq, to_sq)) {
        for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
          if (_build_ok(from_sq, to_sq, build_sq)) {
            moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::ARTEMIS);
          }
        }
      }

      for (sq_i second_sq : Constants::NEIGHBOURS[to_sq]) {
        if (second_sq == from_sq || !_move_checks(to_sq, second_sq) || _blocked_by_athena(to_sq, second_sq)) continue;

        // Second move is quiet (relative to start)
        if (_blocks[second_sq] <= _blocks[from_sq] && !_artemis_climb_back_step(from_sq, second_sq)) {
            for (sq_i build_sq : Constants::NEIGHBOURS[second_sq]) {
                if (_build_ok(from_sq, second_sq, build_sq)) {
                    moves.emplace_back(from_sq, second_sq, build_sq, Constants::God::ARTEMIS);
                }
            }
        }
      }
    }
  }
  return moves;
}

// --- Athena ---
std::vector<Moves::Move> Board::_generate_climber_athena_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];
    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
      if (!_move_checks(from_sq, to_sq)) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          const auto win = _blocks[to_sq] == 3;
          auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ATHENA);
          mv.winning = win;
          moves.emplace_back(mv);
        }
      }
    }
  }
  return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_athena_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
      if (!_move_checks(from_sq, to_sq)) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::ATHENA);
        }
      }
    }
  }
  return moves;
}

// --- Atlas ---
std::vector<Moves::Move> Board::_generate_climber_atlas_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (!_move_checks(from_sq, to_sq)) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ATLAS);
          move.original_height = _blocks[build_sq];
          const auto win = _blocks[to_sq] == 3;
          auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ATLAS);
          mv.original_height = _blocks[build_sq];
          mv.winning = win;
          moves.emplace_back(mv);
          if (_blocks[build_sq] < 4) {
            auto dome_move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ATLAS);
            dome_move.dome = true;
            dome_move.original_height = _blocks[build_sq];
            dome_move.winning = win;
            moves.emplace_back(dome_move);
          }
        }
      }
    }
  }
  return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_atlas_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (!_move_checks(from_sq, to_sq)) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ATLAS);
          move.original_height = _blocks[build_sq];
          moves.emplace_back(move);
          if (_blocks[build_sq] < 4) {
            auto dome_move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::ATLAS);
            dome_move.dome = true;
            dome_move.original_height = _blocks[build_sq];
            moves.emplace_back(dome_move);
          }
        }
      }
    }
  }
  return moves;
}

// --- Demeter ---
std::vector<Moves::Move> Board::_generate_climber_demeter_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];

        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            if (!_move_checks(from_sq, to_sq)) continue;
            std::vector<sq_i> build_sqs;

            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    build_sqs.push_back(build_sq);
                }
            }
            for (size_t j = 0; j < build_sqs.size(); ++j) {
                const auto win = _blocks[to_sq] == 3;
                auto mv = Moves::Move(from_sq, to_sq, build_sqs[j], Constants::God::DEMETER);
                mv.winning = win;
                moves.emplace_back(mv);
                for (size_t k = j + 1; k < build_sqs.size(); ++k) {
                    auto move = Moves::Move(from_sq, to_sq, build_sqs[j], Constants::God::DEMETER);
                    move.extra_build_sq = build_sqs[k];
                    move.winning = win;
                    moves.emplace_back(move);
                }
            }
        }
    }
    return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_demeter_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];

        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            if (!_move_checks(from_sq, to_sq)) continue;
            std::vector<sq_i> build_sqs;

            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    build_sqs.push_back(build_sq);
                }
            }

            for (size_t j = 0; j < build_sqs.size(); ++j) {
                moves.emplace_back(from_sq, to_sq, build_sqs[j], Constants::God::DEMETER);

                for (size_t k = j + 1; k < build_sqs.size(); ++k) {
                    auto move = Moves::Move(from_sq, to_sq, build_sqs[j], Constants::God::DEMETER);
                    move.extra_build_sq = build_sqs[k];
                    moves.emplace_back(move);
                }
            }
        }
    }
    return moves;
}

// --- Hephaestus ---
std::vector<Moves::Move> Board::_generate_climber_hephaestus_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];

        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            if (!_move_checks(from_sq, to_sq)) continue;

            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    const auto win = _blocks[to_sq] == 3;
                    auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::HEPHAESTUS);
                    mv.winning = win;
                    moves.emplace_back(mv);
                    if (_blocks[build_sq] < 2) {
                        auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::HEPHAESTUS);
                        move.extra_build_sq = build_sq;
                        move.winning = win;
                        moves.emplace_back(move);
                    }
                }
            }
        }
    }
    return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_hephaestus_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];

        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            if (!_move_checks(from_sq, to_sq)) continue;

            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::HEPHAESTUS);
                    if (_blocks[build_sq] < 2) {
                        auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::HEPHAESTUS);
                        move.extra_build_sq = build_sq;
                        moves.emplace_back(move);
                    }
                }
            }
        }
    }
    return moves;
}

// --- Hermes ---
std::vector<Moves::Move> Board::_generate_climber_hermes_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];
        // Standard moves only, as other Hermes moves are non-climbing
        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
            if (!_move_checks(from_sq, to_sq)) continue;
            if (_blocked_by_athena(from_sq, to_sq)) continue;

            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    const auto win = _blocks[to_sq] == 3;
                    auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::OLD_HERMES);
                    mv.winning = win;
                    moves.emplace_back(mv);
                }
            }
        }
    }
    return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_hermes_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;
    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];
        int8_t h = _blocks[from_sq];

        // Standard quiet moves
        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
            if (!_move_checks(from_sq, to_sq)) continue;
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::OLD_HERMES);
                }
            }
        }

        // Build without moving (inherently quiet)
        for (sq_i build_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_build_ok(from_sq, from_sq, build_sq)) {
                moves.emplace_back(from_sq, from_sq, build_sq, Constants::God::OLD_HERMES);
            }
        }

        // Multi-step ground moves (inherently quiet)
        std::array<bool, 25> visited{};
        std::deque<sq_i> q;
        q.push_back(from_sq);
        visited[from_sq] = true;
        while (!q.empty()) {
            sq_i curr = q.front();
            q.pop_front();
            for (sq_i next_sq : Constants::NEIGHBOURS[curr]) {
                if (visited[next_sq] || !is_free(next_sq) || _blocks[next_sq] != h) continue;
                visited[next_sq] = true;
                for (sq_i build_sq : Constants::NEIGHBOURS[next_sq]) {
                    if (_build_ok(from_sq, next_sq, build_sq)) {
                        moves.emplace_back(from_sq, next_sq, build_sq, Constants::God::OLD_HERMES);
                    }
                }
                q.push_back(next_sq);
            }
        }
    }
    return moves;
}

// --- Hermes ---
// A turn is either a normal move (one worker, one step, its level may change, it builds) or the
// power: each worker walks along its own level, one after the other, then either one builds.
// Climbs are normal moves only. Quiet moves are the downward steps plus every power result.
// Same-level single steps are power results too, so they are generated once, as power moves.
// Workers are interchangeable, so the power is generated by final squares, not by route: each
// unordered pair of end squares appears once, whatever order or path reaches it.

void Board::_relocate_pair(sq_i from1, sq_i to1, sq_i from2, sq_i to2) {
  const int w1 = _workers_map[from1];
  const int w2 = _workers_map[from2];
  const int p = _player_of_worker(w1);
  _xor_hash(Constants::ZOBRIST_WORKERS[from1][p] ^ Constants::ZOBRIST_WORKERS[from2][p] ^
            Constants::ZOBRIST_WORKERS[to1][p] ^ Constants::ZOBRIST_WORKERS[to2][p]);
  _workers_map[from1] = -1;
  _workers_map[from2] = -1;
  _workers[w1] = to1;
  _workers[w2] = to2;
  _workers_map[to1] = w1;
  _workers_map[to2] = w2;
}

uint32_t Board::_level_reach(sq_i start, uint32_t blocked) const {
  // `blocked`: opponents plus wherever the other own worker stands at that moment. The board
  // itself is not changed between the two walks, so occupancy comes only from this mask.
  const int8_t level = _blocks[start];
  uint32_t seen = 1u << start;
  sq_i stack[25];
  int top = 0;
  stack[top++] = start;
  while (top) {
    const sq_i sq = stack[--top];
    for (sq_i next : Constants::NEIGHBOURS[sq]) {
      if (((seen | blocked) >> next) & 1u || _blocks[next] != level) continue;
      seen |= 1u << next;
      stack[top++] = next;
    }
  }
  return seen;
}

std::array<uint32_t, 25> Board::_hermes_power_finals() const {
  // finals[x] has bit y set when the workers can end on x (first worker) and y (second).
  std::array<uint32_t, 25> finals{};
  const int start_idx = (_turn == 1) ? 0 : 2;
  const sq_i a = _workers[start_idx];
  const sq_i b = _workers[start_idx + 1];
  const bool same_level = _blocks[a] == _blocks[b];
  const uint32_t opponents = (1u << _workers[2 - start_idx]) | (1u << _workers[3 - start_idx]);
  const uint32_t reach_a = _level_reach(a, opponents | (1u << b));
  const uint32_t reach_b = _level_reach(b, opponents | (1u << a));
  for (int order = 0; order < 2; ++order) {
    const sq_i first = order ? b : a;
    const sq_i second = order ? a : b;
    const uint32_t reach_first = order ? reach_b : reach_a;
    // On different levels the walks cannot meet, so the second reach does not depend on x.
    const uint32_t reach_second_fixed = order ? reach_a : reach_b;
    for (uint32_t xs = reach_first; xs; xs &= xs - 1) {
      const int x = std::countr_zero(xs);
      const uint32_t ys = same_level ? _level_reach(second, opponents | (1u << x)) : reach_second_fixed;
      if (order == 0) finals[x] |= ys;
      else for (uint32_t m = ys; m; m &= m - 1) finals[std::countr_zero(m)] |= 1u << x;
    }
    if (!same_level) break; // independent walks: the other order adds nothing
  }
  return finals;
}

std::vector<Moves::Move> Board::_generate_climber_hermes_power_moves() const {
  // Climbs are normal moves: the same as Old Hermes.
  auto moves = _generate_climber_hermes_moves();
  for (auto& mv : moves) mv.god = Constants::God::HERMES;
  return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_hermes_power_moves() const {
  std::vector<Moves::Move> moves;
  moves.reserve(512);
  const int start_idx = (_turn == 1) ? 0 : 2;
  const sq_i a = _workers[start_idx];
  const sq_i b = _workers[start_idx + 1];

  // Normal moves down a level (the only quiet normal moves the power does not cover).
  for (int i = 0; i < 2; ++i) {
    const sq_i from_sq = _workers[start_idx + i];
    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] >= _blocks[from_sq] || !is_free(to_sq)) continue;
      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::HERMES);
        }
      }
    }
  }

  // The power, one move per unordered pair of end squares and build square.
  const auto finals = _hermes_power_finals();
  const uint32_t opponents = (1u << _workers[2 - start_idx]) | (1u << _workers[3 - start_idx]);
  for (int x = 0; x < 25; ++x) {
    for (uint32_t ys = finals[x]; ys; ys &= ys - 1) {
      const int y = std::countr_zero(ys);
      // Keep (x, y) unless (y, x) also exists and comes first.
      if (y < x && ((finals[y] >> x) & 1u)) continue;
      uint32_t builds = 0;
      for (sq_i s : Constants::NEIGHBOURS[x]) builds |= 1u << s;
      for (sq_i s : Constants::NEIGHBOURS[y]) builds |= 1u << s;
      builds &= ~((1u << x) | (1u << y) | opponents);
      for (uint32_t m = builds; m; m &= m - 1) {
        const sq_i build_sq = static_cast<sq_i>(std::countr_zero(m));
        if (_blocks[build_sq] >= 4) continue;
        // Name the moving worker first, so a one-worker walk reads as "f t b".
        auto mv = x == a ? Moves::Move(b, static_cast<sq_i>(y), build_sq, Constants::God::HERMES)
                         : Moves::Move(a, static_cast<sq_i>(x), build_sq, Constants::God::HERMES);
        if (x != a && y != b) {
          mv.from2 = b;
          mv.to2 = static_cast<sq_i>(y);
        }
        moves.push_back(mv);
      }
    }
  }
  return moves;
}

bool Board::_hermes_power_move_is_valid(const Moves::Move& move) const {
  // Phase 1 already checked that from_sq is ours and that it does not climb under Athena.
  const int start_idx = (_turn == 1) ? 0 : 2;
  const sq_i a = _workers[start_idx];
  const sq_i b = _workers[start_idx + 1];
  const sq_i other = move.from_sq == a ? b : a;
  if (move.from2 >= 0 && move.from2 != other) return false;
  const sq_i x = move.to_sq;
  const sq_i y = move.from2 >= 0 ? move.to2 : other;
  if (x == y || x < 0 || x > 24 || y < 0 || y > 24) return false;

  // A normal move: one worker, one step, possibly changing level, and it builds.
  if (move.from2 < 0 && move.from_sq != x && _complete_checks(move.from_sq, x, move.build_sq)) {
    return true;
  }
  // The power: (x, y) is reachable for (from_sq, other), in either labelling.
  // finals is labelled (a's end, b's end); the workers are alike, so either labelling counts.
  const auto finals = _hermes_power_finals();
  const bool reachable = ((finals[x] >> y) & 1u) || ((finals[y] >> x) & 1u);
  if (!reachable) return false;
  const sq_i build = move.build_sq;
  if (build < 0 || build > 24 || build == x || build == y || _blocks[build] >= 4) return false;
  const int occupant = _workers_map[build];
  if (occupant != -1 && _is_opponent_worker(occupant)) return false;
  return adj_ok(x, build) || adj_ok(y, build);
}

// --- Minotaur ---
std::vector<Moves::Move> Board::_generate_climber_minotaur_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];

        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
            if (_blocks[to_sq] - _blocks[from_sq] > 1) continue;
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            auto occupant = _which_worker_is_here(to_sq);
            if (_blocks[to_sq] == 4 || (occupant && _is_ally_worker(*occupant))) continue;
            std::optional<sq_i> push_sq;
            if (occupant && _is_opponent_worker(*occupant)) {
                int dx = (to_sq % 5) - (from_sq % 5);
                int dy = (to_sq / 5) - (from_sq / 5);
                int push_col = (to_sq % 5) + dx;
                int push_row = (to_sq / 5) + dy;
                if (push_row < 0 || push_row > 4 || push_col < 0 || push_col > 4) continue;
                push_sq = push_row * 5 + push_col;
                if (!is_free(*push_sq)) continue;
            }
            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (push_sq && *push_sq == build_sq) continue;
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::MINOTAUR);
                    move.minotaur_pushed = push_sq.has_value();
                    const auto win = _blocks[to_sq] == 3;
                    move.winning = win;
                    moves.emplace_back(move);
                }
            }
        }
    }
    return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_minotaur_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];

        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
            if (_blocks[to_sq] - _blocks[from_sq] > 1) continue;
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            auto occupant = _which_worker_is_here(to_sq);
            if (_blocks[to_sq] == 4 || (occupant && _is_ally_worker(*occupant))) continue;
            std::optional<sq_i> push_sq;
            if (occupant && _is_opponent_worker(*occupant)) {
                int dx = (to_sq % 5) - (from_sq % 5);
                int dy = (to_sq / 5) - (from_sq / 5);
                int push_col = (to_sq % 5) + dx;
                int push_row = (to_sq / 5) + dy;
                if (push_row < 0 || push_row > 4 || push_col < 0 || push_col > 4) continue;
                push_sq = push_row * 5 + push_col;
                if (!is_free(*push_sq)) continue;
            }
            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (push_sq && *push_sq == build_sq) continue;
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::MINOTAUR);
                    move.minotaur_pushed = push_sq.has_value();
                    moves.emplace_back(move);
                }
            }
        }
    }
    return moves;
}

// --- Pan ---
std::vector<Moves::Move> Board::_generate_climber_pan_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] <= _blocks[from_sq] &&
        // This is not a climber but is wincon
        !(_blocks[to_sq] == 0 && _blocks[from_sq] >= 2)
      ) continue; // Climber check
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (!_move_checks(from_sq, to_sq)) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          const auto win = _blocks[to_sq] == 3 || (_blocks[from_sq] >= 2 && _blocks[to_sq] == 0);
          auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::PAN);
          mv.winning = win;
          moves.emplace_back(mv);
        }
      }
    }
  }
  return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_pan_moves() const {
  std::vector<Moves::Move> moves;
    moves.reserve(250);
  int start_idx = (_turn == 1) ? 0 : 2;

  for (int i = 0; i < 2; ++i) {
    sq_i from_sq = _workers[start_idx + i];

    for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
      if (_blocks[to_sq] > _blocks[from_sq] ||
        // This is quiet but is wincon
        (_blocks[to_sq] == 0 && _blocks[from_sq] >= 2)
      ) continue; // Quiet check
      if (_blocked_by_athena(from_sq, to_sq)) continue;
      if (!_move_checks(from_sq, to_sq)) continue;

      for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
        if (_build_ok(from_sq, to_sq, build_sq)) {
          moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::PAN);
        }
      }
    }
  }
  return moves;
}

// --- Prometheus ---
std::vector<Moves::Move> Board::_generate_climber_prometheus_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;

    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];
        // Only standard moves can be climbing moves for Prometheus
        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] <= _blocks[from_sq]) continue; // Climber check
            if (!_move_checks(from_sq, to_sq)) continue;
            if (_blocked_by_athena(from_sq, to_sq)) continue;

            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    const auto win = _blocks[to_sq] == 3;
                    auto mv = Moves::Move(from_sq, to_sq, build_sq, Constants::God::PROMETHEUS);
                    mv.winning = win;
                    moves.emplace_back(mv);
                }
            }
        }
    }
    return moves;
}

std::vector<Moves::Move> Board::_generate_quiet_prometheus_moves() const {
    std::vector<Moves::Move> moves;
    moves.reserve(250);
    int start_idx = (_turn == 1) ? 0 : 2;
    for (int i = 0; i < 2; ++i) {
        sq_i from_sq = _workers[start_idx + i];
        // Generate quiet moves without pre-build
        for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
            if (_blocks[to_sq] > _blocks[from_sq]) continue; // Quiet check
            if (!_move_checks(from_sq, to_sq)) continue;
            if (_blocked_by_athena(from_sq, to_sq)) continue;
            for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                if (_build_ok(from_sq, to_sq, build_sq)) {
                    moves.emplace_back(from_sq, to_sq, build_sq, Constants::God::PROMETHEUS);
                }
            }
        }
        // Generate moves with pre-build (inherently quiet)
        for (sq_i opt_build_sq : Constants::NEIGHBOURS[from_sq]) {
            if (!_build_ok(from_sq, from_sq, opt_build_sq)) continue;
            for (sq_i to_sq : Constants::NEIGHBOURS[from_sq]) {
                int temp_h_adj = (to_sq == opt_build_sq) ? 1 : 0;
                if (_blocks[to_sq] + temp_h_adj > _blocks[from_sq]) continue;
                if (!is_free(to_sq) && to_sq != from_sq) continue;
                if (!adj_ok(from_sq, to_sq)) continue;
                for (sq_i build_sq : Constants::NEIGHBOURS[to_sq]) {
                    if (_build_ok(from_sq, to_sq, build_sq)) {
                        auto move = Moves::Move(from_sq, to_sq, build_sq, Constants::God::PROMETHEUS);
                        move.extra_build_sq = opt_build_sq;
                        if (move.build_sq == move.extra_build_sq && _blocks[move.build_sq] == 3) continue;
                        moves.emplace_back(move);
                    }
                }
            }
        }
    }
    return moves;
}

  bool Board::artemis_path(sq_i from, sq_i to, std::optional<sq_i>& intermediate) const {
    intermediate.reset();
    if (from == to || !is_free(to)) return false;
    // Report the winning route when an h3-to-h3 move can step down and back up.
    if (const auto mid = _artemis_climb_back_step(from, to)) {
      intermediate = *mid;
      return true;
    }
    if (_move_checks(from, to) && !_blocked_by_athena(from, to)) return true;

    for (sq_i mid : Constants::NEIGHBOURS[from]) {
      if (_move_checks(from, mid) && !_blocked_by_athena(from, mid) &&
          _move_checks(mid, to) && !_blocked_by_athena(mid, to)) {
        intermediate = mid;
        return true;
      }
    }
    return false;
  }

  bool Board::is_valid_move(const Moves::Move& move) const {
    // --- Phase 1: Basic universal checks ---

    // The worker at from_sq must belong to the current player.
    auto worker_idx_opt = _which_worker_is_here(move.from_sq);
    if (!worker_idx_opt.has_value() || _is_opponent_worker(*worker_idx_opt)) {
        return false;
    }

    // The god associated with the move must match the current player's god.
    int current_player_idx = (_turn == 1) ? 0 : 1;
    if (_gods[current_player_idx] != move.god) {
        return false;
    }

    // Athena's effect: If active, the current player cannot move up.
    if (_blocked_by_athena(move.from_sq, move.to_sq)) {
        return false;
    }

    // --- Phase 2: God-specific validation ---

    switch (move.god) {
        case Constants::God::ATHENA:
        case Constants::God::PAN: {
            return _complete_checks(move.from_sq, move.to_sq, move.build_sq);
        }

        case Constants::God::APOLLO:
        case Constants::God::OLD_APOLLO: {
            if (_blocks[move.to_sq] - _blocks[move.from_sq] > 1 || !adj_ok(move.from_sq, move.to_sq))
                return false;

            auto occupant = _which_worker_is_here(move.to_sq);
            if (_blocks[move.to_sq] == 4 || (occupant && _is_ally_worker(*occupant)))
                return false;
            if (occupant && move.god == Constants::God::APOLLO && _blocks[move.to_sq] > _blocks[move.from_sq])
                return false;

            // Build square cannot be where the opponent will be moved to.
            if (occupant && move.build_sq == move.from_sq)
                return false;

            return _build_ok(move.from_sq, move.to_sq, move.build_sq);
        }

        case Constants::God::ARTEMIS: {
            std::optional<sq_i> intermediate;
            return artemis_path(move.from_sq, move.to_sq, intermediate) &&
                   _build_ok(move.from_sq, move.to_sq, move.build_sq);
        }

        case Constants::God::ATLAS: {
            if (!_move_checks(move.from_sq, move.to_sq)) return false;
            if (move.dome && _blocks[move.build_sq] == 4) return false;
            return _build_ok(move.from_sq, move.to_sq, move.build_sq);
        }

        case Constants::God::DEMETER: {
            if (!_complete_checks(move.from_sq, move.to_sq, move.build_sq)) return false;
            if (move.extra_build_sq) {
                if (*move.extra_build_sq == move.build_sq) return false;
                if (!_build_ok(move.from_sq, move.to_sq, *move.extra_build_sq)) return false;
            }
            return true;
        }

        case Constants::God::HEPHAESTUS: {
            if (!_complete_checks(move.from_sq, move.to_sq, move.build_sq)) return false;
            if (move.extra_build_sq) {
                if (*move.extra_build_sq != move.build_sq) return false;
                // The second build cannot place a 4th level (dome).
                // So the height before the first build must be < 2.
                if (_blocks[move.build_sq] >= 2) return false;
            }
            return true;
        }

        case Constants::God::OLD_HERMES: {
            // Case 1: Standard one-step move.
            bool standard_move_ok = _move_checks(move.from_sq, move.to_sq);

            // Case 2: Build without moving.
            bool build_in_place_ok = (move.from_sq == move.to_sq);

            // Case 3: Multi-step move on the same level.
            bool multi_move_ok = false;
            if (!standard_move_ok && !build_in_place_ok) {
                int8_t h = _blocks[move.from_sq];
                std::array<bool, 25> visited{};
                std::deque<sq_i> q;
                q.push_back(move.from_sq);
                visited[move.from_sq] = true;
                while(!q.empty()) {
                    sq_i curr = q.front(); q.pop_front();
                    if (curr == move.to_sq) {
                        multi_move_ok = true;
                        break;
                    }
                    for (sq_i next_sq : Constants::NEIGHBOURS[curr]) {
                        if (!visited[next_sq] && is_free(next_sq) && _blocks[next_sq] == h) {
                            visited[next_sq] = true;
                            q.push_back(next_sq);
                        }
                    }
                }
            }

            if (!standard_move_ok && !build_in_place_ok && !multi_move_ok) return false;

            return _build_ok(move.from_sq, move.to_sq, move.build_sq);
        }

        case Constants::God::HERMES:
            return _hermes_power_move_is_valid(move);

        case Constants::God::MINOTAUR: {
            if (_blocks[move.to_sq] - _blocks[move.from_sq] > 1 || !adj_ok(move.from_sq, move.to_sq))
                return false;

            auto occupant = _which_worker_is_here(move.to_sq);
            if (_blocks[move.to_sq] == 4 || (occupant && _is_ally_worker(*occupant)))
                return false;

            std::optional<sq_i> push_sq;
            if (occupant) { // Must be an opponent
                push_sq = _calculate_push_square(move.from_sq, move.to_sq);
                if (!push_sq || !is_free(*push_sq)) return false;
            }

            if (push_sq && *push_sq == move.build_sq) return false;
            return _build_ok(move.from_sq, move.to_sq, move.build_sq);
        }

        case Constants::God::PROMETHEUS: {
            if (move.extra_build_sq) { // Pre-build move
                if (!_build_ok(move.from_sq, move.from_sq, *move.extra_build_sq)) return false;

                // Cannot move up after building
                int temp_h_adj = (move.to_sq == *move.extra_build_sq) ? 1 : 0;
                if (_blocks[move.to_sq] + temp_h_adj > _blocks[move.from_sq]) return false;

                if (!adj_ok(move.from_sq, move.to_sq)) return false;
                if (move.from_sq != move.to_sq && !is_free(move.to_sq)) return false;

            } else { // Standard move
                if (!_move_checks(move.from_sq, move.to_sq)) return false;
            }

            return _build_ok(move.from_sq, move.to_sq, move.build_sq);
        }

        default:
            return false;
    }
}



  bool operator < (const Board & lhs,
    const Board & rhs) {

    return lhs._hash < rhs._hash;

  }

} // namespace Santorini