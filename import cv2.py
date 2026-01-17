import cv2
import mediapipe as mp
import socket

# UDP Settings - matches Arduino code
ESP_IP   = "192.168.4.1"   # Robot's IP
UDP_PORT = 4210

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # UDP

# MediaPipe Hands
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.75,
    min_tracking_confidence=0.75
)

# Webcam
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Error: Cannot open webcam!")
    exit()

print("Hand Gesture Control Started!")
print("Connect to 'ESP32Robot' WiFi and run this script.")
print("Gestures: Fist=Forward, Open Palm=Stop, Victory=Left/Right, Thumb Down=Backward")
print("Press 'Q' to quit")

prev_cmd = None

def get_gesture(landmarks):
    thumb  = landmarks[4]
    index  = landmarks[8]
    middle = landmarks[12]
    ring   = landmarks[16]
    pinky  = landmarks[20]
    wrist  = landmarks[0]

    # Finger up if tip is above wrist
    def up(tip): return tip.y < wrist.y - 0.08

    t_up = up(thumb)
    i_up = up(index)
    m_up = up(middle)
    r_up = up(ring)
    p_up = up(pinky)

    # Fist → Forward
    if not (i_up or m_up or r_up or p_up):
        return 'F'

    # Open Palm → Stop
    if i_up and m_up and r_up and p_up:
        return 'S'

    # Victory (index + middle up) → Left/Right
    if i_up and m_up and not r_up and not p_up:
        if thumb.x < wrist.x - 0.1:
            return 'L'
        elif thumb.x > wrist.x + 0.1:
            return 'R'
        else:
            return 'F'  # neutral = forward

    # Thumb down + others up → Backward
    if not t_up and i_up and m_up and r_up and p_up:
        return 'B'

    return None

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)  # Mirror view
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)

    cmd = None
    if results.multi_hand_landmarks:
        for hand in results.multi_hand_landmarks:
            mp_drawing.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)
            cmd = get_gesture(hand.landmark)

    if cmd and cmd != prev_cmd:
        sock.sendto(cmd.encode(), (ESP_IP, UDP_PORT))
        prev_cmd = cmd
        print(f"Sent: {cmd} → {'Forward' if cmd=='F' else 'Backward' if cmd=='B' else 'Left' if cmd=='L' else 'Right' if cmd=='R' else 'Stop'}")

    cv2.imshow("Hand Gesture Control - Q to Quit", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Cleanup
sock.sendto(b'S', (ESP_IP, UDP_PORT))  # Stop on exit
print("\nStopped robot and quit.")
cap.release()
cv2.destroyAllWindows()
sock.close()