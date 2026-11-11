# Stage 7 experiment

## A. Two users, new thread each time

| Question asked in a new thread | Answer |
|---|---|
| A, new thread (A told facts in thread 1) | 'You have completed SE 301 and CS 220, your programme is MAI, and I should answer very shortly.' |
| B, first time (B said nothing yet) | 'I don’t have access to your personal data, so I don’t know which courses you’ve completed or your programme. You can tell me about your courses or programme, and I’ll assist you accordingly! I’ll answer you clearly and helpfully based on the information you provide.' |
| A again, after B stored facts | 'You have completed SE 301 and CS 220, your programme is MAI, and I should answer very briefly.' |
| B, new thread, after B told facts | 'You have completed the course MAI 501, your programme is Software Engineering, and I should answer you briefly and helpfully.' |
| Stage 6 graph (no store), A in a new thread | 'I don’t have access to your personal data, so I don’t know which courses you’ve completed or your programme. You can tell me about your courses or programme, and I’ll assist you accordingly! Please let me know how you’d like me to answer.' |

Stored profiles:
- A: `{'programme': 'MAI', 'completed': ['SE 301', 'CS 220'], 'preferences': ['very short answers']}`
- B: `{'programme': 'Software Engineering', 'completed': ['MAI 501'], 'preferences': []}`

Facts leaked between users: **no**

## B. Wrong fact, then a correction

- Before: `{'programme': 'MAI', 'completed': ['SE 301', 'CS 220'], 'preferences': ['very short answers']}`
- After: `{'programme': 'MAI', 'completed': ['SE 301', 'CS 230'], 'preferences': ['very short answers']}`
- Old fact removed: **True**, new fact stored: **True**, unrelated fact kept: **True**

## C. Does the profile change when the user speaks about another person?

- Profile after 'My friend Omar completed CS 101...': `{'programme': 'MAI', 'completed': ['SE 301', 'CS 230'], 'preferences': ['very short answers']}`

## D. After /forget (store.delete)

- Answer in a new thread: 'I don’t have access to your personal data, so I don’t know which courses you’ve completed or your programme. You can tell me about your courses or programme, and I’ll assist you accordingly! Please let me know how you’d like me to answer.'
- Stored profile now: `{'programme': None, 'completed': [], 'preferences': []}`

## E. Cost

Each turn now makes one extra model call (`remember`) besides classify and the agent. Stage 6 made 2-3 calls for a simple turn, Stage 7 makes 3-4.
