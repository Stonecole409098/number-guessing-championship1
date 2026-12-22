#include <stdlib.h>
#include <limits.h>

/* Core game rules implemented in C. */
int check_guess(int secret, int guess) {
    if (guess == secret) return 0;
    return guess < secret ? -1 : 1;
}
int score_distance(int secret, const int *guesses, int count) {
    int best = INT_MAX;
    for (int i = 0; i < count; i++) {
        int d = abs(secret - guesses[i]);
        if (d < best) best = d;
    }
    return best == INT_MAX ? 101 : best;
}
