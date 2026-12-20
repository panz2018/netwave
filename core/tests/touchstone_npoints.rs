use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Mutex, MutexGuard, OnceLock};

use netwave::frequency::NpointsError;
use netwave::touchstone::Touchstone;

struct CountingAllocator;

static ALLOCATIONS: AtomicUsize = AtomicUsize::new(0);
static TEST_LOCK: OnceLock<Mutex<()>> = OnceLock::new();

thread_local! {
    static MEASURE_ALLOCATIONS: Cell<bool> = const { Cell::new(false) };
}

fn record_allocation() {
    if MEASURE_ALLOCATIONS.with(|active| active.get()) {
        ALLOCATIONS.fetch_add(1, Ordering::Relaxed);
    }
}

fn lock_test() -> MutexGuard<'static, ()> {
    TEST_LOCK
        .get_or_init(|| Mutex::new(()))
        .lock()
        .unwrap_or_else(|e| e.into_inner())
}

#[global_allocator]
static ALLOCATOR: CountingAllocator = CountingAllocator;

unsafe impl GlobalAlloc for CountingAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record_allocation();
        unsafe { System.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record_allocation();
        unsafe { System.alloc_zeroed(layout) }
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        record_allocation();
        unsafe { System.realloc(ptr, layout, new_size) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}

#[test]
fn npoints_reads_axis_length_without_allocating() {
    let _guard = lock_test();
    let ordinary = Touchstone::from_text("# GHZ S RI R 50\n1.0 0.5 0.25", Some(1), None).unwrap();
    let empty = Touchstone::from_text("# GHZ S RI R 50\n", Some(1), None).unwrap();

    assert_eq!(ordinary.npoints().unwrap(), 1);
    assert_eq!(empty.npoints().unwrap(), 0);

    let ordinary_count = ordinary.npoints().unwrap();
    let empty_count = empty.npoints().unwrap();
    MEASURE_ALLOCATIONS.with(|active| active.set(true));
    let before = ALLOCATIONS.load(Ordering::Relaxed);
    for _ in 0..1000 {
        let ordinary_value = ordinary.npoints().unwrap();
        let empty_value = empty.npoints().unwrap();
        assert_eq!(ordinary_value, ordinary_count);
        assert_eq!(empty_value, empty_count);
    }
    MEASURE_ALLOCATIONS.with(|active| active.set(false));
    assert_eq!(ALLOCATIONS.load(Ordering::Relaxed), before);
}

#[test]
fn npoints_error_preserves_overflow_and_drop() {
    let _guard = lock_test();
    #[cfg(target_pointer_width = "64")]
    {
        let value = u32::MAX as usize + 1;
        let overflow = netwave::frequency::PointCountOverflow { value };
        let wrapped = NpointsError::from(overflow);
        assert!(matches!(wrapped, NpointsError::Overflow(_)));
        assert!(wrapped.to_string().contains("exceeds u32"));
    }

    let dropped = NpointsError::from(netwave::Dropped);
    assert_eq!(dropped.to_string(), "data has been dropped");
}
