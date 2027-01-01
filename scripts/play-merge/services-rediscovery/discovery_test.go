// Run only the filegroup slice, using the frozen Soong module factory.
package rediscovery

import (
	"encoding/json"
	"os"
	"reflect"
	"strings"
	"testing"

	"android/soong/android"
)

type request struct {
	Modules      map[string]string
	Stock, Added []string
	Expected     map[string]map[string][]string
}

func TestDiscovery(t *testing.T) {
	var input request
	raw, err := os.ReadFile("input.json")
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &input); err != nil {
		t.Fatal(err)
	}
	for _, variant := range []string{"stock", "candidate", "forbidden"} {
		t.Run(variant, func(t *testing.T) {
			fs := android.MockFS{}
			for bp, text := range input.Modules {
				fs[bp] = []byte(text)
			}
			for _, name := range input.Stock {
				fs[name] = nil
			}
			if variant != "stock" {
				for _, name := range input.Added {
					fs[name] = nil
				}
			}
			if variant == "forbidden" {
				fs["outside/Android.bp"] = []byte(`filegroup {name:"forbidden", srcs:[":framework-core-sources"]}`)
			}
			fixture := android.GroupFixturePreparers(
				android.PrepareForTestWithDefaults, android.PrepareForTestWithFilegroup,
				android.PrepareForTestWithVisibility, fs.AddToFixture(),
				android.FixtureModifyProductVariables(func(v android.FixtureProductVariables) {
					v.BuildFlags = map[string]string{"RELEASE_CONSCRYPT_NSC": ""}
					v.BuildFlagTypes = map[string]string{"RELEASE_CONSCRYPT_NSC": "unspecified"}
				}))
			if variant == "forbidden" {
				fixture.ExtendWithErrorHandler(android.FixtureExpectsOneErrorPattern(
					`module "forbidden": depends on //frameworks/base/core/java:framework-core-sources which is not visible`)).RunTest(t)
				return
			}
			result := fixture.RunTest(t)
			expected := input.Expected[variant]
			if len(expected) != 5 {
				t.Fatal("missing expected groups")
			}
			for name, want := range expected {
				for _, module := range []string{name, "consumer-" + name} {
					src := result.ModuleForTests(t, module, "").Module().(interface{ Srcs() android.Paths }).Srcs()
					got := src.Strings()
					if !reflect.DeepEqual(got, want) {
						for i := 0; i < len(want) && i < len(got); i++ {
							if want[i] != got[i] {
								t.Fatalf("%s index %d got %s want %s", module, i, got[i], want[i])
							}
						}
						t.Fatalf("%s got %d want %d", module, len(got), len(want))
					}
					if module == name && strings.HasPrefix(name, "services.core-") {
						for _, path := range src {
							if "frameworks/base/services/core/java/"+path.Rel() != path.String() {
								t.Fatal("unexpected module-relative path")
							}
						}
					}
				}
				t.Logf("%s %d", name, len(want))
			}
		})
	}
}
