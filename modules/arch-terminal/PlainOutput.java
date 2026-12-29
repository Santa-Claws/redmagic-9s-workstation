package org.redmagicworkstation.archterminal;

/** Consume terminal control sequences even when reads split them across chunks. */
final class PlainOutput {
    private enum State { TEXT, ESC, CSI, STRING, STRING_ESC }
    private State state = State.TEXT;

    String filter(String input) {
        StringBuilder out = new StringBuilder();
        for (int i=0; i<input.length(); i++) {
            char c = input.charAt(i);
            switch (state) {
                case TEXT:
                    if (c == 27) state = State.ESC;
                    else if (c == 155) state = State.CSI;
                    else if (c == 157) state = State.STRING;
                    else if (c == '\n' || c == '\t' || !Character.isISOControl(c)) out.append(c);
                    break;
                case ESC:
                    if (c == '[') state = State.CSI;
                    else if (c == ']' || c == 'P' || c == '^' || c == '_') state = State.STRING;
                    else if (c >= '0') state = State.TEXT;
                    break;
                case CSI:
                    if (c >= '@' && c <= '~') state = State.TEXT;
                    break;
                case STRING:
                    if (c == 7 || c == 156) state = State.TEXT;
                    else if (c == 27) state = State.STRING_ESC;
                    break;
                case STRING_ESC:
                    state = c == '\\' ? State.TEXT : State.STRING;
                    break;
            }
        }
        return out.toString();
    }
}
