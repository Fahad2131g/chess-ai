from flask import Flask, request, jsonify, render_template
import chess
import random
import math
import os

app = Flask(__name__, template_folder='../templates')

# Global board state (for simplicity; in production use sessions)
board = chess.Board()

piece_map = {
    'P': '♟', 'R': '♜', 'N': '♞', 'B': '♝', 'Q': '♛', 'K': '♚',
    'p': '♙', 'r': '♖', 'n': '♘', 'b': '♗', 'q': '♕', 'k': '♔'
}

# ---------------- EVALUATION ----------------
def evaluate(b, depth=0):
    if b.is_checkmate():
        return -10000 + depth if b.turn else 10000 - depth

    values = {
        chess.PAWN: 100,
        chess.KNIGHT: 320,
        chess.BISHOP: 330,
        chess.ROOK: 500,
        chess.QUEEN: 900,
        chess.KING: 0
    }

    score = 0
    for square, piece in b.piece_map().items():
        val = values[piece.piece_type]
        if square in [27, 28, 35, 36]:
            val += 10
        score += val if piece.color == chess.WHITE else -val

    return score

# ---------------- RANDOM AI ----------------
def random_move(b):
    moves = list(b.legal_moves)
    return random.choice(moves) if moves else None

# ---------------- ALPHA BETA ----------------
def alphabeta(b, depth, alpha, beta, max_player):
    if depth == 0 or b.is_game_over():
        return evaluate(b, depth)

    moves = list(b.legal_moves)
    moves.sort(key=lambda m: (b.is_capture(m), b.gives_check(m)), reverse=True)

    if max_player:
        best = -math.inf
        for m in moves:
            b.push(m)
            best = max(best, alphabeta(b, depth - 1, alpha, beta, False))
            b.pop()
            alpha = max(alpha, best)
            if beta <= alpha:
                break
        return best
    else:
        best = math.inf
        for m in moves:
            b.push(m)
            best = min(best, alphabeta(b, depth - 1, alpha, beta, True))
            b.pop()
            beta = min(beta, best)
            if beta <= alpha:
                break
        return best

# ---------------- BEST MOVE ----------------
def best_move_ab(b):
    best_score = -math.inf
    best = None
    for m in b.legal_moves:
        b.push(m)
        score = alphabeta(b, 3, -math.inf, math.inf, b.turn == chess.WHITE)
        b.pop()
        if score > best_score:
            best_score = score
            best = m
    return best

# ---------------- BOARD STATE ----------------
def get_board_state(b):
    squares = []
    for i in range(64):
        piece = b.piece_at(i)
        squares.append(piece_map[piece.symbol()] if piece else "")
    return squares

# ---------------- ROUTES ----------------
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/state', methods=['GET'])
def state():
    return jsonify({
        'squares': get_board_state(board),
        'turn': 'white' if board.turn == chess.WHITE else 'black',
        'game_over': board.is_game_over(),
        'result': board.result() if board.is_game_over() else None,
        'in_check': board.is_check(),
        'fen': board.fen()
    })

@app.route('/api/move', methods=['POST'])
def move():
    data = request.json
    from_sq = data.get('from')
    to_sq = data.get('to')
    mode = data.get('mode', 'Easy')

    # Try promotion to queen by default
    move = chess.Move(from_sq, to_sq, promotion=chess.QUEEN)
    if move not in board.legal_moves:
        move = chess.Move(from_sq, to_sq)

    if move not in board.legal_moves:
        return jsonify({'error': 'illegal move'}), 400

    board.push(move)

    ai_from = None
    ai_to = None

    if not board.is_game_over():
        if mode == 'Easy':
            ai = random_move(board)
        else:
            if random.random() < 0.1:
                ai = random_move(board)
            else:
                ai = best_move_ab(board)

        if ai:
            ai_from = ai.from_square
            ai_to = ai.to_square
            board.push(ai)

    return jsonify({
        'squares': get_board_state(board),
        'turn': 'white' if board.turn == chess.WHITE else 'black',
        'game_over': board.is_game_over(),
        'result': board.result() if board.is_game_over() else None,
        'in_check': board.is_check(),
        'ai_from': ai_from,
        'ai_to': ai_to,
        'fen': board.fen()
    })

@app.route('/api/legal_moves', methods=['POST'])
def legal_moves():
    data = request.json
    from_sq = data.get('from')
    moves = [m.to_square for m in board.legal_moves if m.from_square == from_sq]
    return jsonify({'moves': moves})

@app.route('/api/hint', methods=['GET'])
def hint():
    best = best_move_ab(board)
    if best:
        return jsonify({'from': best.from_square, 'to': best.to_square})
    return jsonify({'from': None, 'to': None})

@app.route('/api/reset', methods=['POST'])
def reset():
    global board
    board = chess.Board()
    return jsonify({'squares': get_board_state(board), 'turn': 'white', 'game_over': False})

if __name__ == '__main__':
    app.run(debug=True)
