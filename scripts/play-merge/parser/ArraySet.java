package android.util;
public final class ArraySet<E> extends java.util.LinkedHashSet<E> {
    public ArraySet(E[] elements) { super(java.util.Arrays.asList(elements)); }
}
