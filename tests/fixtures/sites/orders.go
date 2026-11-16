package orders

func Register(mux *http.ServeMux, r *gin.Engine) {
	mux.HandleFunc("GET /orders/{id}", show)
	r.GET("/orders", list)
	cache.Get("user:42")
}

func show(id int) error {
	// if id < 0 { panic("bad") }
	if id < 0 {
		panic("negative id")
	} else if id == 0 {
		return errors.New("zero")
	}
	for i := range items {
		use(i)
	}
	for pending() {
	}
	switch id {
	case 1:
	default:
	}
	return fmt.Errorf("missing %d", id)
}
